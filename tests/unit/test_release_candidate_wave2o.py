from __future__ import annotations

from services.orchestrator.hardening import (
    build_canonical_field_map,
    build_compatibility_check_report,
    build_operator_workflow_summary,
    build_release_candidate_report,
)
from services.orchestrator.research_artifacts import compare_runs_payload, validate_all_artifacts


def test_release_candidate_artifact_validators_and_statuses() -> None:
    canonical = build_canonical_field_map(run_id="run_x", artifact_schema_version="v1")
    compatibility = build_compatibility_check_report(
        run_id="run_x",
        artifact_schema_version="v1",
        artifacts={
            "final_result": {"run_id": "run_x"},
            "run_summary": {"run_id": "run_x"},
            "release_readiness_report": {"release_status": "release_ready"},
            "replay_report": {"replay_status": "replay_match"},
            "lifecycle_transition_log": {"current_state": "archived"},
        },
    )
    workflow = build_operator_workflow_summary(
        run_id="run_x",
        artifact_schema_version="v1",
        lifecycle_transition_log={"current_state": "archived"},
        review_packet={"review_status": "approved"},
        promotion_execution_report={"execution_status": "promoted"},
        replay_report={"replay_status": "replay_match"},
        release_readiness_report={"release_status": "release_ready"},
    )
    release = build_release_candidate_report(
        run_id="run_x",
        artifact_schema_version="v1",
        release_readiness_report={"integrity_ok": True, "release_status": "release_ready"},
        compatibility_check_report=compatibility,
        operator_workflow_summary=workflow,
        benchmark_results={"pass_rate": 0.91},
        adversarial_score_summary={"confidence_penalty": 0.1},
        replay_report={"replay_status": "replay_match"},
        canonical_field_map=canonical,
    )
    assert release["release_candidate_status"] == "world_class_release_candidate"
    assert workflow["workflow_steps"][-1]["step"] == "release-status"

    errors = validate_all_artifacts(
        {
            "canonical_field_map": canonical,
            "compatibility_check_report": compatibility,
            "operator_workflow_summary": workflow,
            "release_candidate_report": release,
            "final_result": {"run_id": "run_x", "epistemic_scorecard": {}},
        }
    )
    expected_artifacts = {
        "canonical_field_map",
        "compatibility_check_report",
        "operator_workflow_summary",
        "release_candidate_report",
    }
    filtered = [e for e in errors if e.artifact in expected_artifacts]
    assert not filtered


def test_operator_workflow_validate_and_release_status_steps_require_release_readiness_signal() -> None:
    workflow = build_operator_workflow_summary(
        run_id="run_x",
        artifact_schema_version="v1",
        lifecycle_transition_log={"current_state": "archived"},
        review_packet={"review_status": "queued"},
        promotion_execution_report={"execution_status": "promoted"},
        replay_report={"replay_status": "replay_match"},
        release_readiness_report={},
    )
    steps = {row["step"]: row["status"] for row in workflow["workflow_steps"]}
    assert steps["validate"] == "missing"
    assert steps["release-status"] == "missing"


def test_release_candidate_compare_highlights() -> None:
    left = {
        "release_candidate_report": {"release_candidate_status": "not_yet_release_candidate", "blockers": ["x"], "warnings": []},
        "compatibility_check_report": {"compatibility_result": "incompatible", "checks": [{"status": "fail"}]},
    }
    right = {
        "release_candidate_report": {
            "release_candidate_status": "strong_release_candidate_with_warnings",
            "blockers": [],
            "warnings": ["y"],
        },
        "compatibility_check_report": {"compatibility_result": "compatible", "checks": [{"status": "pass"}]},
    }
    report = compare_runs_payload(left, right)
    assert "release_candidate_report" in report["changed_artifacts"]
    assert report["highlights"]["compatibility_check_report"]["right_result"] == "compatible"
