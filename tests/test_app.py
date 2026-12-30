from __future__ import annotations

import asyncio
import io

import httpx
import pymupdf
import pytest
from docx import Document
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import _configured_allowed_origins, app
from backend.security import AuthenticatedUser, require_user
from backend.storage import SupabaseUserStore


@pytest.mark.parametrize(
    ("path", "method", "origin"),
    [
        ("/api/contracts", "GET", "https://prinka-zycus-assignment.vercel.app"),
        ("/api/dashboard/stats", "GET", "http://localhost:5173"),
        ("/api/analyze", "POST", "http://127.0.0.1:5173"),
    ],
)
def test_cors_preflight_allows_configured_origins(
    path: str,
    method: str,
    origin: str,
) -> None:
    response = TestClient(app).options(
        path,
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": method,
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin
    allowed_headers = response.headers["access-control-allow-headers"].lower()
    assert "authorization" in allowed_headers
    assert "content-type" in allowed_headers


def test_cors_preflight_rejects_unconfigured_origin() -> None:
    response = TestClient(app).options(
        "/api/contracts",
        headers={
            "Origin": "https://untrusted.example",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )

    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers


def test_cors_origins_allow_additional_configured_origins_and_reject_wildcard() -> None:
    origins = _configured_allowed_origins("https://preview.example, https://preview.example/")

    assert origins.count("https://preview.example") == 1
    with pytest.raises(ValueError, match="must not contain"):
        _configured_allowed_origins("*")


def test_health_sample_and_demo_analysis(monkeypatch) -> None:
    monkeypatch.setenv("APP_DEMO_MODE", "true")
    client = TestClient(app)

    health = client.get("/api/health")
    sample = client.get("/api/sample")
    analysis = client.post(
        "/api/analyze",
        json={"name": "Demo agreement", "text": "Payment is due Net 15 days."},
    )

    assert health.status_code == 200
    assert sample.status_code == 200
    assert sample.json()["filename"] == "demo.txt"
    assert analysis.status_code == 200
    result = analysis.json()
    assert result["provider"] == "local-rule-demo"
    assert any(item["rule_id"] == "PAY" and item["status"] == "violation" for item in result["findings"])
    assert any(item["status"] == "not_run_demo_mode" for item in result["stages"])


def test_authentication_is_required_outside_demo(monkeypatch) -> None:
    monkeypatch.delenv("APP_DEMO_MODE", raising=False)
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_ANON_KEY", raising=False)
    client = TestClient(app)

    response = client.get("/api/me")

    assert response.status_code == 401


def test_contract_and_export_routes_require_authentication(monkeypatch) -> None:
    monkeypatch.delenv("APP_DEMO_MODE", raising=False)
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_ANON_KEY", raising=False)
    client = TestClient(app)

    responses = [
        client.get("/api/contracts"),
        client.get("/api/review-queue"),
        client.get("/api/dashboard/stats"),
        client.post("/api/export", json={"clauses": ["Private"], "edits": {}}),
        client.post("/api/contracts/not-a-user-contract/export"),
    ]

    assert [response.status_code for response in responses] == [401] * len(responses)


def test_live_analysis_reports_missing_gemini_configuration(monkeypatch) -> None:
    monkeypatch.delenv("APP_DEMO_MODE", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    app.dependency_overrides[require_user] = lambda: AuthenticatedUser(
        user_id="test-user",
        email=None,
        access_token="test-token",
    )
    try:
        response = TestClient(app).post(
            "/api/analyze",
            json={"name": "Test agreement", "text": "Payment is due Net 30."},
        )
    finally:
        app.dependency_overrides.pop(require_user, None)

    assert response.status_code == 503
    assert "GEMINI_API_KEY" in response.json()["detail"]


def test_missing_supabase_table_returns_migration_guidance(monkeypatch) -> None:
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "publishable-test-key")

    class MissingTableClient:
        def __init__(self, **_kwargs) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args) -> None:
            return None

        async def request(self, *_args, **_kwargs):
            return httpx.Response(404, json={"code": "PGRST205"})

    monkeypatch.setattr("backend.storage.httpx.AsyncClient", MissingTableClient)
    store = SupabaseUserStore(
        AuthenticatedUser(user_id="test-user", email=None, access_token="test-token")
    )

    with pytest.raises(HTTPException) as error:
        asyncio.run(store.request("GET", "playbooks"))

    assert error.value.status_code == 503
    assert "Apply the initial database migration" in error.value.detail


def test_txt_extraction_and_invalid_upload(monkeypatch) -> None:
    monkeypatch.setenv("APP_DEMO_MODE", "true")
    client = TestClient(app)

    extracted = client.post(
        "/api/extract",
        files={"file": ("sample.txt", b"Payment is due Net 30 days.", "text/plain")},
    )
    invalid = client.post(
        "/api/extract",
        files={"file": ("sample.exe", b"not a contract", "application/octet-stream")},
    )

    assert extracted.status_code == 200
    assert extracted.json()["text"] == "Payment is due Net 30 days."
    assert invalid.status_code == 415


def test_scanned_pdf_returns_explicit_ocr_error(monkeypatch) -> None:
    monkeypatch.setenv("APP_DEMO_MODE", "true")
    document = pymupdf.open()
    document.new_page()
    pdf_data = document.tobytes()
    document.close()
    client = TestClient(app)

    response = client.post(
        "/api/extract",
        files={"file": ("scan.pdf", pdf_data, "application/pdf")},
    )

    assert response.status_code == 422
    assert "OCR" in response.json()["detail"]


def test_demo_docx_export_contains_requested_edit_only(monkeypatch) -> None:
    monkeypatch.setenv("APP_DEMO_MODE", "true")
    client = TestClient(app)

    response = client.post(
        "/api/export",
        json={
            "clauses": ["Original payment clause.", "Unchanged termination clause."],
            "edits": {"0": "Accepted Net 30 payment clause."},
        },
    )

    assert response.status_code == 200
    document = Document(io.BytesIO(response.content))
    paragraphs = [paragraph.text for paragraph in document.paragraphs]
    assert "Accepted Net 30 payment clause." in paragraphs
    assert "Unchanged termination clause." in paragraphs
    assert "Original payment clause." not in paragraphs
