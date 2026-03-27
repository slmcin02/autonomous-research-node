from __future__ import annotations

from typing import Any

REQUIRED_TOP_KEYS = {"suite_id", "challenge_set_results", "calibration_summary", "stress_test_summary"}


def validate_epistemic_eval_bundle(bundle: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    missing = sorted(REQUIRED_TOP_KEYS - set(bundle))
    if missing:
        errors.append(f"missing top-level fields: {', '.join(missing)}")
        return errors

    challenge = bundle.get("challenge_set_results", {})
    calibration = bundle.get("calibration_summary", {})
    stress = bundle.get("stress_test_summary", {})

    if not isinstance(challenge.get("fixtures"), list) or not challenge.get("fixtures"):
        errors.append("challenge_set_results.fixtures must be a non-empty list")
    else:
        for idx, fixture in enumerate(challenge["fixtures"]):
            checks = fixture.get("expected_checks")
            if not isinstance(checks, dict):
                errors.append(f"fixtures[{idx}].expected_checks must be a dict")
            selected = fixture.get("selected")
            if not isinstance(selected, dict):
                errors.append(f"fixtures[{idx}].selected must be a dict")

    for key in [
        "verdict_accuracy",
        "confidence_range_compliance",
        "overconfidence_flag_rate",
        "unsupported_high_confidence_rate",
        "unresolved_low_evidence_correct",
    ]:
        value = calibration.get(key)
        if not isinstance(value, (float, int)):
            errors.append(f"calibration_summary.{key} must be numeric")

    if not isinstance(calibration.get("verdict_distribution"), dict):
        errors.append("calibration_summary.verdict_distribution must be a dict")
    if not isinstance(calibration.get("confidence_distribution"), dict):
        errors.append("calibration_summary.confidence_distribution must be a dict")

    if not isinstance(stress.get("outcomes"), list) or not stress.get("outcomes"):
        errors.append("stress_test_summary.outcomes must be a non-empty list")
    else:
        for idx, row in enumerate(stress["outcomes"]):
            if not isinstance(row.get("passed"), bool):
                errors.append(f"stress_test_summary.outcomes[{idx}].passed must be a bool")
            if not row.get("perturbation"):
                errors.append(f"stress_test_summary.outcomes[{idx}].perturbation missing")

    failed = [row for row in stress.get("outcomes", []) if isinstance(row, dict) and not row.get("passed", False)]
    if int(stress.get("failed", -1)) != len(failed):
        errors.append("stress_test_summary.failed count does not match outcomes")
    if bool(stress.get("passed", False)) != (len(failed) == 0):
        errors.append("stress_test_summary.passed inconsistent with outcomes")

    return errors
