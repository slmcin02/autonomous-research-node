from __future__ import annotations

from typing import Any


def downgrade(confidence: float, amount: float = 0.15) -> float:
    return max(0.0, round(confidence - amount, 3))


CONFIDENCE_SANITY_RULES: dict[str, dict[str, Any]] = {
    "unsupported_claim_confidence_cap": {
        "description": "Unsupported claims must not retain high confidence.",
        "cap": 0.35,
    },
    "unresolved_low_coverage_cap": {
        "description": "Low-coverage unresolved states are confidence-capped.",
        "cap": 0.45,
        "coverage_threshold": 0.34,
    },
    "major_contradiction_penalty": {
        "description": "Major contradiction pressure applies a confidence penalty and cap.",
        "cap": 0.4,
        "penalty": 0.12,
    },
    "mixed_state_cap": {
        "description": "Mixed verdicts must remain less confident than strongly supported states.",
        "cap": 0.72,
    },
}


def _clamp(confidence: float) -> float:
    return max(0.0, min(0.99, confidence))


def apply_confidence_sanity(
    *,
    confidence: float,
    hypothesis_verdict: str,
    contradiction_severity: str,
    coverage_score: float,
    claim_ledger: list[dict[str, Any]],
) -> dict[str, Any]:
    adjusted = _clamp(float(confidence))
    applied_rules: list[dict[str, Any]] = []
    warnings: list[str] = []

    has_unsupported_claim = any(claim.get("verdict") == "unsupported" for claim in claim_ledger)
    if has_unsupported_claim:
        cap = float(CONFIDENCE_SANITY_RULES["unsupported_claim_confidence_cap"]["cap"])
        if adjusted > cap:
            adjusted = cap
            warnings.append("unsupported_claim_capped")
            applied_rules.append({"rule_id": "unsupported_claim_confidence_cap", "cap": cap})

    low_coverage_threshold = float(CONFIDENCE_SANITY_RULES["unresolved_low_coverage_cap"]["coverage_threshold"])
    if hypothesis_verdict == "unresolved" and float(coverage_score) < low_coverage_threshold:
        cap = float(CONFIDENCE_SANITY_RULES["unresolved_low_coverage_cap"]["cap"])
        if adjusted > cap:
            adjusted = cap
            warnings.append("low_coverage_unresolved_capped")
            applied_rules.append(
                {
                    "rule_id": "unresolved_low_coverage_cap",
                    "cap": cap,
                    "coverage_score": round(float(coverage_score), 4),
                }
            )

    if contradiction_severity == "major":
        penalty = float(CONFIDENCE_SANITY_RULES["major_contradiction_penalty"]["penalty"])
        cap = float(CONFIDENCE_SANITY_RULES["major_contradiction_penalty"]["cap"])
        penalized = _clamp(adjusted - penalty)
        if penalized < adjusted or adjusted > cap:
            adjusted = min(penalized, cap)
            warnings.append("major_contradiction_penalty_applied")
            applied_rules.append({"rule_id": "major_contradiction_penalty", "cap": cap, "penalty": penalty})

    if hypothesis_verdict == "mixed":
        cap = float(CONFIDENCE_SANITY_RULES["mixed_state_cap"]["cap"])
        if adjusted > cap:
            adjusted = cap
            warnings.append("mixed_state_capped")
            applied_rules.append({"rule_id": "mixed_state_cap", "cap": cap})

    return {
        "base_confidence": round(_clamp(float(confidence)), 4),
        "adjusted_confidence": round(_clamp(adjusted), 4),
        "warnings": warnings,
        "applied_rules": applied_rules,
    }
