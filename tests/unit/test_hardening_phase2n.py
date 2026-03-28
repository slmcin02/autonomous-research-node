from __future__ import annotations

import json
from pathlib import Path

from services.orchestrator.hardening import (
    build_artifact_bundle_manifest,
    build_performance_budget_report,
    build_recovery_report,
    build_release_readiness_report,
    build_replay_report,
    build_schema_version_registry,
    evaluate_manifest_integrity,
)
from services.orchestrator.research_artifacts import compare_runs_payload, validate_all_artifacts


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_replay_report_match_and_drift() -> None:
    source = {"final_result": {"run_id": "r1", "selected_hypothesis_id": "h1"}}
    replay_same = {"final_result": {"run_id": "r1", "selected_hypothesis_id": "h1"}}
    replay_diff = {"final_result": {"run_id": "r2", "selected_hypothesis_id": "h2"}}

    matched = build_replay_report(
        source_run_id="r1",
        replay_run_id="r2",
        compared_artifacts=["final_result"],
        source_artifacts=source,
        replay_artifacts=replay_same,
    )
    assert matched["replay_status"] == "replay_match"

    drifted = build_replay_report(
        source_run_id="r1",
        replay_run_id="r2",
        compared_artifacts=["final_result"],
        source_artifacts=source,
        replay_artifacts=replay_diff,
    )
    assert drifted["replay_status"] == "replay_drifted"
    assert "final_result" in drifted["drifted_artifacts"]


def test_manifest_integrity_and_schema_registry(tmp_path: Path) -> None:
    run_dir = tmp_path / "artifacts" / "runs" / "run_x"
    _write_json(run_dir / "final_result.json", {"run_id": "run_x"})
    paths = {"final_result": str(run_dir / "final_result.json")}
    registry = build_schema_version_registry(
        run_id="run_x",
        artifact_schema_version="v1",
        artifact_versions={"final_result": "v1"},
        required_artifacts=["final_result"],
        optional_artifacts=[],
    )
    manifest = build_artifact_bundle_manifest(
        run_id="run_x",
        artifact_schema_version="v1",
        artifact_paths=paths,
        schema_registry=registry,
        lineage={},
    )
    integrity = evaluate_manifest_integrity(manifest)
    assert integrity["ok"] is True


def test_recovery_budget_release_and_compare() -> None:
    recovery = build_recovery_report(
        run_id="run_x",
        artifact_schema_version="v1",
        node_progress=["planner", "retriever"],
        resumability_report={"resumable": True, "resumed_stages": ["planner"], "reused_artifacts": ["hypotheses"]},
        run_summary={"artifact_paths": {}},
        failed_nodes=["critic"],
    )
    assert "failed_node_after_partial_output" in recovery["failure_modes"]

    budget = build_performance_budget_report(
        run_id="run_x",
        artifact_schema_version="v1",
        node_progress=["n1", "n2"],
        adaptive_reasoning_summary={"rounds_run": 2},
        evidence_count=3,
        artifact_paths={"a": "/tmp/nope"},
    )
    assert budget["node_count"] == 2

    release = build_release_readiness_report(
        run_id="run_x",
        artifact_schema_version="v1",
        integrity_ok=True,
        benchmark_health="healthy",
        operator_state="archived",
        replay_status="replay_match",
        recovery_report=recovery,
        schema_registry_ok=True,
        unresolved_blockers=[],
    )
    assert release["release_status"] in {
        "release_ready",
        "release_ready_with_warnings",
        "release_candidate_only",
        "not_release_ready",
    }

    left = {"performance_budget_report": {"node_count": 1}}
    right = {"performance_budget_report": {"node_count": 2}}
    compare = compare_runs_payload(left, right)
    assert "performance_budget_report" in compare["changed_artifacts"]


def test_new_artifact_validators_from_bundle_fixture() -> None:
    artifacts = {
        "replay_report": {
            "source_run_id": "a",
            "replay_run_id": "b",
            "matched_artifacts": [],
            "drifted_artifacts": [],
            "replay_status": "replay_not_requested",
            "replay_rationale": "n/a",
        },
        "recovery_report": {
            "run_id": "b",
            "failure_modes": ["completed_without_interruption"],
            "recovery_summary": {},
            "recoverable_components": [],
            "resumed_components": [],
            "regenerated_components": [],
            "missing_artifacts": [],
        },
        "artifact_bundle_manifest": {
            "run_id": "b",
            "artifacts": [
                {
                    "artifact_name": "x",
                    "path": "x",
                    "schema_version": "v1",
                    "created_at_utc": "now",
                    "size_bytes": 0,
                    "sha256": None,
                    "required": False,
                    "lineage": {},
                    "exists": False,
                }
            ],
        },
        "schema_version_registry": {
            "required_artifacts": [],
            "optional_artifacts": [],
            "registry": [{"artifact_name": "x", "schema_version": "v1", "required": False}],
        },
        "performance_budget_report": {
            "node_count": 1,
            "rounds_run": 1,
            "evidence_count": 1,
            "artifact_count": 1,
            "artifact_bundle_size_bytes": 1,
            "budget_limits": {},
            "budget_flags": {},
        },
        "release_readiness_report": {
            "release_status": "release_candidate_only",
            "unresolved_blockers": [],
            "warnings": [],
        },
    }
    errors = [e for e in validate_all_artifacts(artifacts) if e.artifact in artifacts]
    assert not errors
