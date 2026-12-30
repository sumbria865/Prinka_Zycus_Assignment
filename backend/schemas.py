from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


FindingStatus = Literal[
    "compliant", "violation", "uncertain", "not_applicable", "insufficient"
]


class AnalysisFinding(BaseModel):
    id: str
    clause_id: str | None = None
    clause: int | None = None
    category: str
    requirement: str
    original_text: str = ""
    evidence: str = ""
    rule_id: str
    rule: str
    status: FindingStatus
    severity: Literal["high", "medium", "low"]
    explanation: str
    reason: str
    replacement: str = ""
    confidence: int = Field(ge=0, le=100)
    confidence_explanation: str
    review: bool
    human_review_reason: str = ""
    decision: Literal["accepted", "rejected", "escalated", "pending"] = "pending"
    note: str = ""


class AnalysisStage(BaseModel):
    stage: str
    status: str


class AnalysisResponse(BaseModel):
    id: str
    name: str
    createdAt: str
    clauses: list[str]
    findings: list[AnalysisFinding]
    steps: list[str]
    stages: list[AnalysisStage] = Field(default_factory=list)
    provider: str
    playbook_version: str
    analysis_id: str | None = None
    clause_records: list[dict[str, Any]] = Field(default_factory=list)
    status: str | None = None


class ClauseTag(BaseModel):
    clause_id: str
    category: str = Field(min_length=1, max_length=80)


class ClauseTagging(BaseModel):
    clauses: list[ClauseTag]


class ClauseEvaluation(BaseModel):
    clause_id: str | None
    rule_id: str
    status: FindingStatus
    evidence: str = ""
    explanation: str = Field(min_length=1, max_length=1200)
    confidence_explanation: str = Field(min_length=1, max_length=600)


class ComplianceEvaluation(BaseModel):
    findings: list[ClauseEvaluation]


class Redline(BaseModel):
    clause_id: str
    rule_id: str
    replacement: str = Field(min_length=1, max_length=4000)


class RedlineSet(BaseModel):
    redlines: list[Redline]
