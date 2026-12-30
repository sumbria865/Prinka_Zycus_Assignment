from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel


class PlaybookRule(BaseModel):
    rule_id: str
    category: str
    description: str
    operator: str
    threshold: str | None
    severity: Literal["high", "medium", "low"]
    explanation: str
    version: str = "1.0"


RULES = [
    PlaybookRule(
        rule_id="LIA",
        category="Liability",
        description="Cap at most 12 months of fees",
        operator="less_than_or_equal",
        threshold="12 months",
        severity="high",
        explanation="The written playbook sets a maximum of 12 months. A separate assignment note describes a 12-month minimum; shorter caps remain ambiguous and require human review.",
    ),
    PlaybookRule(
        rule_id="TER",
        category="Termination",
        description="At least 30 days' written notice",
        operator="greater_than_or_equal",
        threshold="30 days",
        severity="medium",
        explanation="Termination for convenience requires at least 30 days' written notice.",
    ),
    PlaybookRule(
        rule_id="REN",
        category="Auto-renewal",
        description="At least 30 days' notice, no penalty",
        operator="greater_than_or_equal",
        threshold="30 days",
        severity="medium",
        explanation="Renewal notice should be at least 30 days and without a penalty.",
    ),
    PlaybookRule(
        rule_id="DAT",
        category="Data ownership",
        description="Data stays with Zycus or its customer",
        operator="ownership",
        threshold=None,
        severity="high",
        explanation="Data processed under the agreement should remain owned by Zycus or its customer.",
    ),
    PlaybookRule(
        rule_id="IND",
        category="Indemnification",
        description="Mutual, not one-sided",
        operator="mutual",
        threshold=None,
        severity="high",
        explanation="Indemnification obligations should be mutual rather than one-sided.",
    ),
    PlaybookRule(
        rule_id="PAY",
        category="Payment",
        description="Net 30 or longer",
        operator="greater_than_or_equal",
        threshold="30 days",
        severity="medium",
        explanation="Payment is due no earlier than 30 days after a valid invoice.",
    ),
    PlaybookRule(
        rule_id="LAW",
        category="Governing law",
        description="Neutral or Zycus-favorable",
        operator="human_interpretation",
        threshold=None,
        severity="medium",
        explanation="Governing law requires human interpretation against the approved jurisdiction list.",
    ),
]

RULE_BY_ID = {rule.rule_id: rule for rule in RULES}


def compare_numeric(
    rule_id: str,
    text: str,
    rule: PlaybookRule | None = None,
) -> tuple[str, str] | None:
    """Return deterministic outcomes only for playbook rules with numeric checks."""
    threshold_match = re.search(r"\d+", rule.threshold or "") if rule else None
    threshold = int(threshold_match.group()) if threshold_match else (12 if rule_id == "LIA" else 30)
    if rule_id == "LIA":
        values = re.findall(r"(\d+)\s*(?:calendar\s+|business\s+)?months?", text, re.I)
        if len(values) != 1:
            return "uncertain", "No single month-based liability cap could be verified."
        months = int(values[0])
        if months > threshold:
            return "violation", f"The cap is {months} months; the written maximum is {threshold}."
        if months < threshold:
            return "uncertain", (
                f"The {months}-month cap is below the written {threshold}-month maximum, "
                "but conflicts with the separate 12-month-minimum assignment note."
            )
        return "compliant", f"The cap is {threshold} months, within the written maximum."

    if rule_id in {"TER", "REN"}:
        values = re.findall(
            r"(\d+)\s*(?:calendar\s+|business\s+)?days?", text, re.I
        )
        if len(values) != 1:
            return "uncertain", "No single notice period could be verified."
        days = int(values[0])
        if days < threshold:
            return "violation", f"Notice is {days} days; at least {threshold} days is required."
        if rule_id == "REN" and "penalty" in text.lower():
            return "uncertain", "The renewal clause mentions a penalty and needs review."
        return "compliant", f"Notice is {days} days."

    if rule_id == "PAY":
        values = re.findall(
            r"(?:net\s*|within\s+\D{0,15}?)(\d+)(?:\s*(?:calendar\s+|business\s+)?days?)?",
            text,
            re.I,
        )
        if len(values) != 1:
            return "uncertain", "A single payment period could not be verified."
        days = int(values[0])
        if days < threshold:
            return "violation", f"Payment is due in {days} days; at least {threshold} days is required."
        return "compliant", f"Payment is due in {days} days."

    return None


def extract_paragraphs(text: str) -> list[dict[str, str]]:
    paragraphs = [line.strip() for line in re.split(r"\r?\n+", text) if line.strip()]
    return [
        {"clause_id": f"C{index:03d}", "text": paragraph}
        for index, paragraph in enumerate(paragraphs, start=1)
    ]
