from __future__ import annotations

from services.orchestrator.operator_control import (
    build_promotion_execution_report,
    build_resumability_report,
    build_review_packet,
    lifecycle_from_reports,
)
from services.orchestrator.research_artifacts import compare_runs_payload
from tests.unit.test_research_artifacts import _valid_bundle


def test_lifecycle_transition_logic_archives_with_resumable_state() -> None:
    resumability = build_resumability_report(
        run_id="run_x",
        artifact_schema_version="v",
        continuation_source_run_id="run_old",
        resumed_stages=["retriever", "analyst"],
        skipped_stages=["planner"],
        reused_artifacts=["evidence_package", "cross_run_memory_snapshot"],
        continuation_rationale="bounded continuation",
    )
    review_packet = {
        "review_required": False,
    }
    promotion_execution = {
        "promotion_decision": "promotable",
        "execution_status": "promoted",
    }
    lifecycle, final_state = lifecycle_from_reports(
        run_id="run_x",
        artifact_schema_version="v",
        promotion_execution_report=promotion_execution,
        review_packet=review_packet,
        resumability_report=resumability,
        mode_label="fallback",
    )
    assert final_state == "archived"
    assert lifecycle["current_state"] == "archived"
    assert any(row["to_state"] == "promoted" for row in lifecycle["transitions"])
    assert any(row["to_state"] == "resumable" for row in lifecycle["transitions"])


def test_review_packet_and_promotion_execution_rules() -> None:
    review_packet = build_review_packet(
        run_id="run_x",
        artifact_schema_version="v",
        promotion_decision_report={"decision": "fallback_only_promotable", "status": "fallback_only_promotable"},
        acceptance_gate_results={"failed_gate_ids": []},
        adversarial_critic_report={"objections": []},
        alternate_explanations={"alternates": []},
        adversarial_score_summary={"confidence_penalty": 0.15, "post_adversarial_confidence": 0.62},
        experiment_queue=[],
    )
    execution = build_promotion_execution_report(
        run_id="run_x",
        artifact_schema_version="v",
        promotion_decision_report={"decision": "fallback_only_promotable", "status": "fallback_only_promotable"},
        review_packet=review_packet,
        review_outcome="approve_fallback_only",
    )
    assert execution["executed"] is True
    assert execution["execution_status"] == "promoted_fallback_only"


def test_compare_payload_contains_operator_artifact_highlights() -> None:
    left = _valid_bundle()
    right = _valid_bundle()
    right["lifecycle_transition_log"]["current_state"] = "blocked"
    right["review_queue"]["items"] = [{"run_id": "run_x"}]
    right["promotion_execution_report"]["execution_status"] = "blocked"

    report = compare_runs_payload(left, right)
    assert "lifecycle_transition_log" in report["changed_artifacts"]
    assert "review_queue" in report["highlights"]
    assert report["highlights"]["promotion_execution_report"]["right_status"] == "blocked"
