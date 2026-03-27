from __future__ import annotations

import json
from pathlib import Path

from services.eval.epistemic_artifact_contracts import validate_epistemic_eval_bundle
from services.eval.epistemic_challenge import (
    compare_challenge_runs,
    load_challenge_fixtures,
    run_challenge_suite,
)

FIXTURES = Path("benchmarks/challenge_sets/epistemic_fallback_challenges.json")


def test_challenge_set_expected_outcomes_and_calibration_metrics() -> None:
    fixtures = load_challenge_fixtures(FIXTURES)
    payload = run_challenge_suite(fixtures, suite_id="unit-epistemic")

    assert payload["challenge_set_results"]["all_expected_checks_passed"] is True
    calibration = payload["calibration_summary"]
    assert calibration["verdict_accuracy"] >= 0.8
    assert calibration["confidence_range_compliance"] >= 0.8
    assert calibration["unsupported_high_confidence_rate"] <= 0.2


def test_stress_test_perturbations_are_recorded_and_ci_safe() -> None:
    fixtures = load_challenge_fixtures(FIXTURES)
    payload = run_challenge_suite(fixtures, suite_id="unit-stress")
    stress = payload["stress_test_summary"]
    perturbations = {row["perturbation"] for row in stress["outcomes"]}

    assert stress["total"] > 0
    assert perturbations == {
        "remove_strongest_support",
        "add_contradiction",
        "reduce_coverage",
        "duplicate_weak_evidence",
        "inject_noisy_high_overlap",
    }


def test_eval_artifact_contract_validation_and_compare_deltas(tmp_path: Path) -> None:
    fixtures = load_challenge_fixtures(FIXTURES)
    left = run_challenge_suite(fixtures, suite_id="left-suite")
    right = json.loads(json.dumps(left))
    right["suite_id"] = "right-suite"
    right["challenge_set_results"]["suite_id"] = "right-suite"
    right["calibration_summary"]["suite_id"] = "right-suite"
    right["stress_test_summary"]["suite_id"] = "right-suite"

    right_fixture = right["challenge_set_results"]["fixtures"][0]
    right_fixture["selected"]["claim_ledger"][0]["verdict"] = "unsupported"
    right_fixture["selected"]["final_confidence"] = 0.75
    right_fixture["expected_checks"]["selected_verdict_class"] = False
    right["calibration_summary"]["overconfidence_flag_rate"] = 0.5
    right["calibration_summary"]["unsupported_high_confidence_rate"] = 0.4

    left_path = tmp_path / "left.json"
    right_path = tmp_path / "right.json"
    left_path.write_text(json.dumps(left), encoding="utf-8")
    right_path.write_text(json.dumps(right), encoding="utf-8")

    assert not validate_epistemic_eval_bundle(left)
    report = compare_challenge_runs(left, right)
    assert report["verdict_flips"]
    assert report["new_overconfidence_cases"] > 0
    assert report["challenge_set_regressions"]
