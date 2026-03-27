from __future__ import annotations

from services.orchestrator.policies.confidence import CONFIDENCE_SANITY_RULES, apply_confidence_sanity


def test_unsupported_claim_confidence_is_capped() -> None:
    result = apply_confidence_sanity(
        confidence=0.82,
        hypothesis_verdict="unsupported",
        contradiction_severity="major",
        coverage_score=0.8,
        claim_ledger=[{"verdict": "unsupported"}],
    )
    assert result["adjusted_confidence"] <= CONFIDENCE_SANITY_RULES["unsupported_claim_confidence_cap"]["cap"]
    assert "unsupported_claim_capped" in result["warnings"]


def test_unresolved_low_coverage_confidence_cap_applies() -> None:
    result = apply_confidence_sanity(
        confidence=0.61,
        hypothesis_verdict="unresolved",
        contradiction_severity="none",
        coverage_score=0.2,
        claim_ledger=[{"verdict": "unresolved"}],
    )
    assert result["adjusted_confidence"] <= CONFIDENCE_SANITY_RULES["unresolved_low_coverage_cap"]["cap"]


def test_mixed_state_cap_prevents_clean_supported_like_confidence() -> None:
    result = apply_confidence_sanity(
        confidence=0.9,
        hypothesis_verdict="mixed",
        contradiction_severity="moderate",
        coverage_score=0.9,
        claim_ledger=[{"verdict": "mixed"}],
    )
    assert result["adjusted_confidence"] <= CONFIDENCE_SANITY_RULES["mixed_state_cap"]["cap"]
