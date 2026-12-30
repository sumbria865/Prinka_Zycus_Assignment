from __future__ import annotations

import asyncio
import io
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

import pymupdf as fitz
from docx import Document
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field

from backend.playbook import RULES, PlaybookRule
from backend.security import AuthenticatedUser, require_user
from backend.schemas import AnalysisResponse
from backend.storage import SupabaseUserStore
from backend.workflow import GeminiStructuredModel, run_analysis, run_demo_analysis


ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / "backend" / ".env")

app = FastAPI(title="ClauseGuard AI", version="1.0.0")

DEFAULT_ALLOWED_ORIGINS = (
    "https://prinka-zycus-assignment.vercel.app",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
)


def _configured_allowed_origins(configured_origins: str | None) -> list[str]:
    additional_origins = [
        origin.strip().rstrip("/")
        for origin in (configured_origins or "").split(",")
        if origin.strip()
    ]
    if "*" in additional_origins:
        raise ValueError("ALLOWED_ORIGINS must not contain '*' when credentials are enabled.")
    return list(dict.fromkeys((*DEFAULT_ALLOWED_ORIGINS, *additional_origins)))


allowed_origins = _configured_allowed_origins(os.getenv("ALLOWED_ORIGINS"))
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


class AnalysisRequest(BaseModel):
    text: str = Field(min_length=1, max_length=200_000)
    name: str = Field(default="Pasted contract", min_length=1, max_length=240)
    source_filename: str | None = Field(default=None, max_length=240)


class DemoExportRequest(BaseModel):
    clauses: list[str] = Field(max_length=1000)
    edits: dict[int, str] = Field(default_factory=dict)


class DecisionRequest(BaseModel):
    decision: Literal["accepted", "rejected", "escalated", "pending"]
    replacement: str = Field(default="", max_length=4000)
    reviewer_comment: str = Field(default="", max_length=2000)


async def _store(user: AuthenticatedUser) -> SupabaseUserStore:
    if user.demo:
        raise HTTPException(
            status_code=409,
            detail="Database persistence is disabled in local demo mode.",
        )
    return SupabaseUserStore(user)


async def _rows(
    store: SupabaseUserStore,
    resource: str,
    *,
    params: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    result = await store.request("GET", resource, params=params)
    if not isinstance(result, list):
        raise HTTPException(status_code=502, detail="The database returned an invalid response.")
    return result


def _one_row(result: Any, message: str) -> dict[str, Any]:
    if isinstance(result, list) and result and isinstance(result[0], dict):
        return result[0]
    raise HTTPException(status_code=502, detail=message)


def _analysis_model() -> GeminiStructuredModel:
    api_key = os.getenv("GEMINI_API_KEY", "")
    if not api_key:
        raise HTTPException(
            status_code=503,
            detail="Live analysis is not configured. Add GEMINI_API_KEY to backend/.env.",
        )
    return GeminiStructuredModel(api_key, os.getenv("GEMINI_MODEL", "gemini-2.5-flash"))


def _uploaded_text(filename: str, data: bytes) -> str:
    suffix = Path(filename).suffix.lower()
    try:
        if suffix == ".docx":
            text = "\n".join(paragraph.text for paragraph in Document(io.BytesIO(data)).paragraphs)
        elif suffix == ".pdf":
            with fitz.open(stream=data, filetype="pdf") as pdf:
                text = "\n".join(page.get_text() for page in pdf)
            if not text.strip():
                raise HTTPException(
                    status_code=422,
                    detail="This PDF has no selectable text. Scanned PDFs require OCR, which is not supported.",
                )
        elif suffix == ".txt":
            text = data.decode("utf-8")
        else:
            raise HTTPException(status_code=415, detail="Use a PDF, DOCX, or UTF-8 TXT file.")
    except HTTPException:
        raise
    except (UnicodeDecodeError, ValueError, fitz.FileDataError) as error:
        raise HTTPException(
            status_code=422,
            detail="Could not read the file. Check that it is a valid PDF, DOCX, or UTF-8 TXT.",
        ) from error
    except Exception as error:
        raise HTTPException(
            status_code=422,
            detail="Could not read the document. Check that the file is valid and not corrupted.",
        ) from error
    if not text.strip():
        raise HTTPException(status_code=422, detail="The document contains no readable text.")
    return text[:200_000]


def _to_ui_finding(
    row: dict[str, Any],
    rule_by_id: dict[str, Any],
    clause_positions: dict[str, int],
    decision: dict[str, Any] | None = None,
) -> dict[str, Any]:
    rule = rule_by_id.get(row.get("rule_id"))
    return {
        "id": row["id"],
        "finding_id": row.get("finding_id", row["id"]),
        "clause_id": row.get("clause_id"),
        "clause": clause_positions.get(row.get("clause_id")),
        "category": row.get("category", "Unmapped"),
        "requirement": rule.description if rule else "Review against the approved playbook.",
        "severity": row.get("severity", "medium"),
        "status": row.get("status", "uncertain"),
        "reason": row.get("explanation", ""),
        "evidence": row.get("evidence", ""),
        "replacement": (
            decision.get("replacement")
            if decision and decision.get("replacement")
            else row.get("replacement", "")
        ),
        "confidence": row.get("confidence"),
        "confidence_explanation": row.get("confidence_explanation", ""),
        "review": bool(row.get("human_review_required")),
        "human_review_reason": row.get("human_review_reason", ""),
        "decision": decision.get("decision") if decision else "pending",
        "note": decision.get("reviewer_comment", "") if decision else "",
        "rule": row.get("rule_id", ""),
    }


async def _contract_review(store: SupabaseUserStore, contract: dict[str, Any]) -> dict[str, Any]:
    contract_id = contract["id"]
    analyses = await _rows(
        store,
        "analysis_runs",
        params={
            "contract_id": f"eq.{contract_id}",
            "select": "id,status,provider,playbook_version,stage_progress,created_at",
            "order": "created_at.desc",
            "limit": "1",
        },
    )
    analysis = analyses[0] if analyses else None
    clauses: list[dict[str, Any]] = []
    findings: list[dict[str, Any]] = []
    if analysis:
        clauses = await _rows(
            store,
            "clauses",
            params={
                "analysis_run_id": f"eq.{analysis['id']}",
                "select": "clause_id,position,category,original_text",
                "order": "position.asc",
            },
        )
        finding_rows = await _rows(
            store,
            "findings",
            params={
                "analysis_run_id": f"eq.{analysis['id']}",
                "select": "id,finding_id,clause_id,category,evidence,rule_id,status,severity,explanation,replacement,confidence,confidence_explanation,human_review_required,human_review_reason",
                "order": "finding_id.asc",
            },
        )
        for row in finding_rows:
            decisions = await _rows(
                store,
                "review_decisions",
                params={
                    "finding_id": f"eq.{row['id']}",
                    "select": "decision,replacement,reviewer_comment",
                    "limit": "1",
                },
            )
            findings.append(
                _to_ui_finding(
                    row,
                    {rule.rule_id: rule for rule in RULES},
                    {clause["clause_id"]: clause["position"] for clause in clauses},
                    decisions[0] if decisions else None,
                )
            )

    return {
        "id": contract_id,
        "name": contract["title"],
        "source_filename": contract.get("source_filename"),
        "createdAt": contract["created_at"],
        "status": analysis.get("status", contract.get("status", "uploaded")) if analysis else contract.get("status", "uploaded"),
        "clauses": [clause["original_text"] for clause in clauses],
        "clause_records": clauses,
        "findings": findings,
        "steps": [
            f"{stage['stage']}: {stage['status']}"
            for stage in analysis.get("stage_progress", [])
        ] if analysis else [],
        "stages": analysis.get("stage_progress", []) if analysis else [],
        "playbook_version": analysis.get("playbook_version") if analysis else None,
        "provider": analysis.get("provider") if analysis else None,
        "analysis_id": analysis.get("id") if analysis else None,
    }


def _make_docx(clauses: list[str], edits: dict[int, str], title: str) -> bytes:
    document = Document()
    document.add_heading(title, 1)
    for index, clause in enumerate(clauses):
        document.add_paragraph(edits.get(index, clause))
    output = io.BytesIO()
    document.save(output)
    return output.getvalue()


@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "demo_mode": os.getenv("APP_DEMO_MODE", "").lower() == "true",
        "supabase_configured": bool(os.getenv("SUPABASE_URL") and os.getenv("SUPABASE_ANON_KEY")),
        "gemini_configured": bool(os.getenv("GEMINI_API_KEY")),
        "gemini_model": os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
    }


@app.get("/api/me")
async def current_profile(user: AuthenticatedUser = Depends(require_user)):
    if user.demo:
        return {"id": user.user_id, "email": None, "demo": True}
    return {"id": user.user_id, "email": user.email, "demo": False}


@app.get("/api/sample")
async def sample_contract():
    sample_path = ROOT / "sample-data" / "demo.txt"
    if not sample_path.is_file():
        raise HTTPException(status_code=404, detail="The local demo agreement is unavailable.")
    return {"filename": sample_path.name, "text": sample_path.read_text(encoding="utf-8")}


@app.post("/api/extract")
async def extract_file(
    file: UploadFile = File(...),
    _user: AuthenticatedUser = Depends(require_user),
):
    filename = file.filename or ""
    data = await file.read(10_000_001)
    if len(data) > 10_000_000:
        raise HTTPException(status_code=413, detail="File exceeds the 10 MB limit.")
    return {"text": _uploaded_text(filename, data)}


@app.post("/api/analyze", response_model=AnalysisResponse)
async def analyze_text(
    body: AnalysisRequest,
    user: AuthenticatedUser = Depends(require_user),
):
    text = body.text.strip()
    if not text:
        raise HTTPException(status_code=422, detail="Contract text is empty.")

    if user.demo:
        try:
            result = run_demo_analysis(text)
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        result.update(
            id=f"demo-{uuid4()}",
            name=body.name,
            createdAt=datetime.now(timezone.utc).isoformat(),
        )
        return result

    model = _analysis_model()
    store = await _store(user)
    playbooks = await _rows(
        store,
        "playbooks",
        params={
            "is_shared": "eq.true",
            "select": "id,name,version",
            "order": "created_at.asc",
            "limit": "1",
        },
    )
    if not playbooks:
        raise HTTPException(status_code=503, detail="No shared playbook is available.")
    playbook = playbooks[0]
    rule_rows = await _rows(
        store,
        "playbook_rules",
        params={
            "playbook_id": f"eq.{playbook['id']}",
            "select": "rule_id,category,description,operator,threshold,severity,explanation",
            "order": "rule_id.asc",
        },
    )
    if not rule_rows:
        raise HTTPException(status_code=503, detail="The selected playbook has no rules.")
    configured_rules = [
        PlaybookRule.model_validate({**row, "version": playbook["version"]})
        for row in rule_rows
    ]
    try:
        result = await asyncio.to_thread(run_analysis, text, model, configured_rules)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except Exception as error:
        raise HTTPException(
            status_code=502,
            detail="The multi-stage AI analysis failed. Check backend logs and try again.",
        ) from error

    contract_result = await store.request(
        "POST",
        "contracts",
        body={
            "user_id": user.user_id,
            "title": body.name,
            "source_filename": body.source_filename,
            "original_text": text,
            "status": "analyzing",
        },
        prefer="return=representation",
    )
    contract = _one_row(contract_result, "Could not save the contract.")
    contract_id = contract["id"]
    run_result = await store.request(
        "POST",
        "analysis_runs",
        body={
            "contract_id": contract_id,
            "user_id": user.user_id,
            "playbook_id": playbook["id"],
            "playbook_version": result["playbook_version"],
            "status": "running",
            "provider": result["provider"],
            "stage_progress": result["stages"],
        },
        prefer="return=representation",
    )
    run = _one_row(run_result, "Could not create an analysis record.")
    clauses = result["clause_records"]
    clause_rows = [
        {
            "analysis_run_id": run["id"],
            "contract_id": contract_id,
            "user_id": user.user_id,
            "clause_id": clause["clause_id"],
            "position": position,
            "category": next(
                (
                    finding["category"]
                    for finding in result["findings"]
                    if finding["clause_id"] == clause["clause_id"]
                ),
                "other",
            ),
            "original_text": clause["text"],
        }
        for position, clause in enumerate(clauses)
    ]
    try:
        if clause_rows:
            await store.request("POST", "clauses", body=clause_rows, prefer="return=minimal")
        finding_rows = [
            {
                "analysis_run_id": run["id"],
                "contract_id": contract_id,
                "user_id": user.user_id,
                "clause_id": finding["clause_id"],
                "finding_id": finding["id"],
                "category": finding["category"],
                "original_clause": finding["original_text"],
                "evidence": finding["evidence"],
                "rule_id": finding["rule_id"],
                "status": finding["status"],
                "severity": finding["severity"],
                "explanation": finding["explanation"],
                "replacement": finding["replacement"],
                "confidence": finding["confidence"],
                "confidence_explanation": finding["confidence_explanation"],
                "human_review_required": finding["review"],
                "human_review_reason": finding["human_review_reason"],
            }
            for finding in result["findings"]
        ]
        if finding_rows:
            saved_findings = await store.request(
                "POST",
                "findings",
                body=finding_rows,
                prefer="return=representation",
            )
            saved_ids = {
                row["finding_id"]: row["id"]
                for row in saved_findings
                if isinstance(row, dict) and row.get("finding_id") and row.get("id")
            }
            for finding in result["findings"]:
                finding["finding_id"] = finding["id"]
                finding["id"] = saved_ids.get(finding["finding_id"], finding["finding_id"])
        await store.request(
            "PATCH",
            "analysis_runs",
            params={"id": f"eq.{run['id']}"},
            body={
                "status": "completed",
                "completed_at": datetime.now(timezone.utc).isoformat(),
            },
            prefer="return=minimal",
        )
        await store.request(
            "PATCH",
            "contracts",
            params={"id": f"eq.{contract_id}"},
            body={"status": "completed"},
            prefer="return=minimal",
        )
    except HTTPException:
        await store.request(
            "PATCH",
            "analysis_runs",
            params={"id": f"eq.{run['id']}"},
            body={"status": "failed", "error_message": "Persistence failed"},
            prefer="return=minimal",
        )
        await store.request(
            "PATCH",
            "contracts",
            params={"id": f"eq.{contract_id}"},
            body={"status": "failed"},
            prefer="return=minimal",
        )
        raise

    result.update(
        id=contract_id,
        name=body.name,
        createdAt=contract["created_at"],
        analysis_id=run["id"],
    )
    return result


@app.get("/api/playbooks")
async def list_playbooks(user: AuthenticatedUser = Depends(require_user)):
    if user.demo:
        return [{"id": "local-demo", "name": "ClauseGuard standard", "version": "1.0", "rules": [r.model_dump() for r in RULES]}]
    store = await _store(user)
    playbooks = await _rows(
        store,
        "playbooks",
        params={"select": "id,name,version,is_shared", "order": "name.asc"},
    )
    results = []
    for playbook in playbooks:
        rules = await _rows(
            store,
            "playbook_rules",
            params={
                "playbook_id": f"eq.{playbook['id']}",
                "select": "rule_id,category,description,operator,threshold,severity,explanation",
                "order": "rule_id.asc",
            },
        )
        results.append({**playbook, "rules": rules})
    return results


@app.get("/api/playbooks/{playbook_id}")
async def get_playbook(playbook_id: str, user: AuthenticatedUser = Depends(require_user)):
    if user.demo and playbook_id == "local-demo":
        return {"id": "local-demo", "name": "ClauseGuard standard", "version": "1.0", "rules": [r.model_dump() for r in RULES]}
    store = await _store(user)
    playbooks = await _rows(
        store,
        "playbooks",
        params={"id": f"eq.{playbook_id}", "select": "id,name,version,is_shared", "limit": "1"},
    )
    if not playbooks:
        raise HTTPException(status_code=404, detail="Playbook not found.")
    rules = await _rows(
        store,
        "playbook_rules",
        params={"playbook_id": f"eq.{playbook_id}", "select": "rule_id,category,description,operator,threshold,severity,explanation", "order": "rule_id.asc"},
    )
    return {**playbooks[0], "rules": rules}


@app.get("/api/contracts")
async def list_contracts(user: AuthenticatedUser = Depends(require_user)):
    if user.demo:
        return []
    store = await _store(user)
    contracts = await _rows(
        store,
        "contracts",
        params={"select": "id,title,source_filename,status,created_at", "order": "created_at.desc", "limit": "100"},
    )
    return [await _contract_review(store, contract) for contract in contracts]


@app.get("/api/contracts/{contract_id}")
async def get_contract(contract_id: str, user: AuthenticatedUser = Depends(require_user)):
    store = await _store(user)
    contracts = await _rows(
        store,
        "contracts",
        params={"id": f"eq.{contract_id}", "select": "id,title,source_filename,status,created_at", "limit": "1"},
    )
    if not contracts:
        raise HTTPException(status_code=404, detail="Contract not found.")
    return await _contract_review(store, contracts[0])


@app.delete("/api/contracts/{contract_id}", status_code=204)
async def delete_contract(contract_id: str, user: AuthenticatedUser = Depends(require_user)):
    store = await _store(user)
    await store.request(
        "DELETE",
        "contracts",
        params={"id": f"eq.{contract_id}"},
        prefer="return=minimal",
    )
    return Response(status_code=204)


@app.get("/api/analysis-status/{analysis_id}")
async def analysis_status(analysis_id: str, user: AuthenticatedUser = Depends(require_user)):
    store = await _store(user)
    rows = await _rows(
        store,
        "analysis_runs",
        params={
            "id": f"eq.{analysis_id}",
            "select": "id,status,stage_progress,error_message,created_at,completed_at",
            "limit": "1",
        },
    )
    if not rows:
        raise HTTPException(status_code=404, detail="Analysis run not found.")
    return rows[0]


@app.get("/api/analyses/{analysis_id}")
async def analysis_results(analysis_id: str, user: AuthenticatedUser = Depends(require_user)):
    store = await _store(user)
    analyses = await _rows(
        store,
        "analysis_runs",
        params={
            "id": f"eq.{analysis_id}",
            "select": "id,contract_id,status,provider,playbook_version,stage_progress,created_at",
            "limit": "1",
        },
    )
    if not analyses:
        raise HTTPException(status_code=404, detail="Analysis run not found.")
    analysis = analyses[0]
    contracts = await _rows(
        store,
        "contracts",
        params={
            "id": f"eq.{analysis['contract_id']}",
            "select": "id,title,source_filename,status,created_at",
            "limit": "1",
        },
    )
    if not contracts:
        raise HTTPException(status_code=404, detail="Contract not found.")
    result = await _contract_review(store, contracts[0])
    return {
        **result,
        "analysis_id": analysis["id"],
        "status": analysis["status"],
        "provider": analysis["provider"],
        "playbook_version": analysis["playbook_version"],
        "stages": analysis["stage_progress"],
        "steps": [
            f"{stage['stage']}: {stage['status']}"
            for stage in analysis["stage_progress"]
        ],
    }


@app.get("/api/review-queue")
async def review_queue(user: AuthenticatedUser = Depends(require_user)):
    if user.demo:
        return []
    store = await _store(user)
    rows = await _rows(
        store,
        "findings",
        params={
            "human_review_required": "eq.true",
            "select": "id,contract_id,analysis_run_id,finding_id,category,rule_id,status,severity,explanation,evidence,confidence,human_review_reason",
            "order": "created_at.asc",
        },
    )
    queue = []
    for finding in rows:
        decisions = await _rows(
            store,
            "review_decisions",
            params={"finding_id": f"eq.{finding['id']}", "select": "decision", "limit": "1"},
        )
        if not decisions or decisions[0]["decision"] in {"pending", "escalated"}:
            contract = await _rows(
                store,
                "contracts",
                params={"id": f"eq.{finding['contract_id']}", "select": "id,title", "limit": "1"},
            )
            if contract:
                queue.append({**finding, "contract": contract[0]})
    return queue


@app.get("/api/dashboard/stats")
async def dashboard_stats(user: AuthenticatedUser = Depends(require_user)):
    if user.demo:
        return {"contracts": 0, "findings": 0, "awaiting_review": 0, "decisions": 0}
    store = await _store(user)
    contracts = await _rows(store, "contracts", params={"select": "id"})
    findings = await _rows(
        store,
        "findings",
        params={"select": "id,human_review_required"},
    )
    decisions = await _rows(store, "review_decisions", params={"select": "finding_id,decision"})
    decided_ids = {row["finding_id"] for row in decisions if row["decision"] in {"accepted", "rejected"}}
    return {
        "contracts": len(contracts),
        "findings": len(findings),
        "awaiting_review": sum(
            1 for row in findings if row["human_review_required"] and row["id"] not in decided_ids
        ),
        "decisions": len(decided_ids),
    }


@app.patch("/api/findings/{finding_id}/decision")
async def update_decision(
    finding_id: str,
    body: DecisionRequest,
    user: AuthenticatedUser = Depends(require_user),
):
    if user.demo:
        raise HTTPException(status_code=409, detail="Demo decisions are stored only in this browser.")
    store = await _store(user)
    findings = await _rows(
        store,
        "findings",
        params={
            "id": f"eq.{finding_id}",
            "select": "id,user_id,human_review_required,status,clause_id,rule_id",
            "limit": "1",
        },
    )
    if not findings:
        raise HTTPException(status_code=404, detail="Finding not found.")
    finding = findings[0]
    if (
        finding["human_review_required"]
        and body.decision in {"accepted", "rejected"}
        and not body.reviewer_comment.strip()
    ):
        raise HTTPException(status_code=422, detail="A reviewer comment is required for this decision.")
    if body.decision == "accepted" and finding["status"] != "compliant" and not body.replacement.strip():
        raise HTTPException(status_code=422, detail="Accepted findings require replacement wording.")

    saved = await store.request(
        "POST",
        "review_decisions?on_conflict=finding_id",
        body={
            "finding_id": finding_id,
            "user_id": user.user_id,
            "decision": body.decision,
            "replacement": body.replacement,
            "reviewer_comment": body.reviewer_comment,
        },
        prefer="resolution=merge-duplicates,return=representation",
    )
    await store.request(
        "POST",
        "audit_logs",
        body={
            "user_id": user.user_id,
            "action": "finding_decision_updated",
            "details": {"finding_id": finding_id, "decision": body.decision},
        },
        prefer="return=minimal",
    )
    return _one_row(saved, "The review decision was not saved.")


@app.post("/api/contracts/{contract_id}/export")
async def export_contract(contract_id: str, user: AuthenticatedUser = Depends(require_user)):
    store = await _store(user)
    contracts = await _rows(
        store,
        "contracts",
        params={"id": f"eq.{contract_id}", "select": "id,title,original_text", "limit": "1"},
    )
    if not contracts:
        raise HTTPException(status_code=404, detail="Contract not found.")
    contract = contracts[0]
    reviews = await _contract_review(store, {**contract, "created_at": datetime.now(timezone.utc).isoformat(), "status": "completed"})
    analysis_id = reviews.get("analysis_id")
    if not analysis_id:
        raise HTTPException(status_code=409, detail="Analyze the contract before exporting.")
    clauses = await _rows(
        store,
        "clauses",
        params={"analysis_run_id": f"eq.{analysis_id}", "select": "clause_id,position,original_text", "order": "position.asc"},
    )
    findings = await _rows(
        store,
        "findings",
        params={"analysis_run_id": f"eq.{analysis_id}", "select": "id,clause_id,finding_id"},
    )
    by_finding_id = {row["finding_id"]: row for row in findings}
    accepted_edits: dict[int, str] = {}
    clause_positions = {clause["clause_id"]: clause["position"] for clause in clauses}
    for finding in reviews["findings"]:
        finding_row = by_finding_id.get(finding["finding_id"])
        if not finding_row:
            continue
        decision = await _rows(
            store,
            "review_decisions",
            params={
                "finding_id": f"eq.{finding_row['id']}",
                "decision": "eq.accepted",
                "select": "replacement",
                "limit": "1",
            },
        )
        if decision and finding_row["clause_id"] is not None:
            position = clause_positions[finding_row["clause_id"]]
            accepted_text = decision[0]["replacement"]
            if position in accepted_edits and accepted_edits[position] != accepted_text:
                raise HTTPException(
                    status_code=409,
                    detail="Multiple accepted findings propose different edits to one clause. Resolve the conflict before export.",
                )
            accepted_edits[position] = accepted_text
    data = _make_docx(
        [clause["original_text"] for clause in clauses],
        accepted_edits,
        "Revised draft — for professional review",
    )
    filename = f"{Path(contract['title']).stem}-reviewed.docx"
    return Response(
        data,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/api/contracts/{contract_id}/report")
async def export_report(contract_id: str, user: AuthenticatedUser = Depends(require_user)):
    review = await get_contract(contract_id, user)
    lines = [
        "ClauseGuard AI — Contract review report",
        f"Contract: {review['name']}",
        f"Playbook version: {review.get('playbook_version') or 'not analyzed'}",
        "AI-assisted review only; not a substitute for professional legal review.",
        "",
    ]
    for finding in review["findings"]:
        lines.extend([
            f"{finding['category']} ({finding['rule']}) — {finding['status']} / {finding['severity']}",
            f"Explanation: {finding['reason']}",
            f"Evidence: {finding['evidence'] or 'None verified'}",
            f"Decision: {finding['decision']}",
            f"Reviewer comment: {finding['note'] or 'None'}",
            "",
        ])
    return Response(
        "\n".join(lines),
        media_type="text/plain; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{Path(review["name"]).stem}-review.txt"'},
    )


@app.post("/api/export")
async def export_demo(body: DemoExportRequest, user: AuthenticatedUser = Depends(require_user)):
    if not user.demo:
        raise HTTPException(
            status_code=403,
            detail="Authenticated exports are generated from saved findings and accepted decisions.",
        )
    for index, replacement in body.edits.items():
        if index < 0 or index >= len(body.clauses) or not replacement.strip():
            raise HTTPException(status_code=422, detail="Export contains an invalid clause edit.")
    return Response(
        _make_docx(body.clauses, body.edits, "Revised draft — for professional review"),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": 'attachment; filename="revised-draft.docx"'},
    )
