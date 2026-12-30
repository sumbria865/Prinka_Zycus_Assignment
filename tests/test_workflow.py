from __future__ import annotations

from pydantic import BaseModel

from backend.schemas import ClauseEvaluation, ClauseTag, ClauseTagging, ComplianceEvaluation, Redline, RedlineSet
from backend.playbook import RULE_BY_ID, compare_numeric
from backend.workflow import run_analysis


class FixtureModel:
    def __init__(self, *, evidence: str, status: str = "violation") -> None:
        self.evidence = evidence
        self.status = status
        self.redline_calls = 0

    def generate(self, schema: type[BaseModel], prompt: str) -> BaseModel:
        if schema is ClauseTagging:
            return ClauseTagging(clauses=[ClauseTag(clause_id="C001", category="Payment")])
        if schema is ComplianceEvaluation:
            return ComplianceEvaluation(
                findings=[
                    ClauseEvaluation(
                        clause_id="C001",
                        rule_id="PAY",
                        status=self.status,
                        evidence=self.evidence,
                        explanation="Payment timing differs from the rule.",
                        confidence_explanation="The relevant days were identified.",
                    )
                ]
            )
        if schema is RedlineSet:
            self.redline_calls += 1
            return RedlineSet(
                redlines=[
                    Redline(
                        clause_id="C001",
                        rule_id="PAY",
                        replacement="Payment is due Net 30 days after a valid invoice.",
                    )
                ]
            )
        raise AssertionError(f"Unexpected structured schema: {schema.__name__}")


def test_workflow_uses_separate_stages_and_deterministic_payment_check() -> None:
    model = FixtureModel(evidence="Payment is due Net 15 days.")

    result = run_analysis("Payment is due Net 15 days.", model)

    finding = next(item for item in result["findings"] if item["rule_id"] == "PAY")
    assert finding["status"] == "violation"
    assert finding["replacement"].startswith("Payment is due Net 30")
    assert finding["confidence"] >= 85
    assert finding["review"] is False
    assert model.redline_calls == 1
    assert [stage["stage"] for stage in result["stages"]] == [
        "Document parsing",
        "Clause extraction agent",
        "Playbook lookup",
        "Compliance analysis agent",
        "Redline generation agent",
        "Evidence, threshold and output validation",
    ]


def test_unverified_evidence_is_uncertain_and_never_redlined() -> None:
    model = FixtureModel(evidence="Payment is due Net 45 days.", status="violation")

    result = run_analysis("Payment is due Net 15 days.", model)

    finding = next(item for item in result["findings"] if item["rule_id"] == "PAY")
    assert finding["status"] == "uncertain"
    assert finding["evidence"] == ""
    assert finding["review"] is True
    assert model.redline_calls == 0


def test_conflicting_liability_minimum_is_routed_to_human_review() -> None:
    class LiabilityModel:
        def generate(self, schema: type[BaseModel], prompt: str) -> BaseModel:
            if schema is ClauseTagging:
                return ClauseTagging(clauses=[ClauseTag(clause_id="C001", category="Liability")])
            if schema is ComplianceEvaluation:
                return ComplianceEvaluation(
                    findings=[
                        ClauseEvaluation(
                            clause_id="C001",
                            rule_id="LIA",
                            status="compliant",
                            evidence="Liability is capped at fees paid in the prior 3 months.",
                            explanation="The clause describes a cap.",
                            confidence_explanation="Evidence matches a liability sentence.",
                        )
                    ]
                )
            if schema is RedlineSet:
                raise AssertionError("Ambiguous liability clause must not be redlined.")
            raise AssertionError(f"Unexpected structured schema: {schema.__name__}")

    result = run_analysis(
        "Liability is capped at fees paid in the prior 3 months.",
        LiabilityModel(),
    )

    finding = next(item for item in result["findings"] if item["rule_id"] == "LIA")
    assert finding["status"] == "uncertain"
    assert finding["review"] is True
    assert "minimum" in finding["reason"]


def test_empty_contract_is_rejected_before_agent_calls() -> None:
    class NeverCalled:
        def generate(self, schema: type[BaseModel], prompt: str) -> BaseModel:
            raise AssertionError("Empty contract should not reach an agent.")

    try:
        run_analysis("  ", NeverCalled())
    except ValueError as error:
        assert "empty" in str(error).lower()
    else:
        raise AssertionError("Empty contract was accepted.")


def test_net_term_without_explicit_days_is_checked_as_days() -> None:
    result = compare_numeric("PAY", "Payment is due Net 45 from the invoice date.", RULE_BY_ID["PAY"])

    assert result == ("compliant", "Payment is due in 45 days.")
