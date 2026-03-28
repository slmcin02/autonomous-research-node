from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from services.orchestrator.artifacts import write_run_artifact
from services.orchestrator.hardening import (
    build_canonical_field_map,
    build_compatibility_check_report,
    build_operator_workflow_summary,
    build_release_candidate_report,
)
from services.orchestrator.research_artifacts import load_run_artifacts, validate_all_artifacts


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate final release-candidate audit artifacts for a run.")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--artifacts-dir", default="artifacts")
    args = parser.parse_args()

    artifacts = load_run_artifacts(args.artifacts_dir, args.run_id)
    final_result = artifacts.get("final_result", {})
    schema_version = final_result.get("artifact_schema_version", "unknown")
    canonical = build_canonical_field_map(run_id=args.run_id, artifact_schema_version=schema_version)
    write_run_artifact(args.artifacts_dir, args.run_id, "canonical_field_map", canonical)

    artifacts = load_run_artifacts(args.artifacts_dir, args.run_id)
    compatibility = build_compatibility_check_report(
        run_id=args.run_id,
        artifact_schema_version=schema_version,
        artifacts=artifacts,
    )
    write_run_artifact(args.artifacts_dir, args.run_id, "compatibility_check_report", compatibility)

    workflow = build_operator_workflow_summary(
        run_id=args.run_id,
        artifact_schema_version=schema_version,
        lifecycle_transition_log=artifacts.get("lifecycle_transition_log", {}),
        review_packet=artifacts.get("review_packet", {}),
        promotion_execution_report=artifacts.get("promotion_execution_report", {}),
        replay_report=artifacts.get("replay_report", {}),
        release_readiness_report=artifacts.get("release_readiness_report", {}),
    )
    write_run_artifact(args.artifacts_dir, args.run_id, "operator_workflow_summary", workflow)

    release = build_release_candidate_report(
        run_id=args.run_id,
        artifact_schema_version=schema_version,
        release_readiness_report=artifacts.get("release_readiness_report", {}),
        compatibility_check_report=compatibility,
        operator_workflow_summary=workflow,
        benchmark_results=artifacts.get("benchmark_results", {}),
        adversarial_score_summary=artifacts.get("adversarial_score_summary", {}),
        replay_report=artifacts.get("replay_report", {}),
        canonical_field_map=canonical,
    )
    write_run_artifact(args.artifacts_dir, args.run_id, "release_candidate_report", release)

    reloaded = load_run_artifacts(args.artifacts_dir, args.run_id)
    errors = validate_all_artifacts(reloaded)
    payload = {
        "run_id": args.run_id,
        "ok": not errors,
        "release_candidate_status": release.get("release_candidate_status"),
        "errors": [{"artifact": err.artifact, "message": err.message} for err in errors],
    }
    print(json.dumps(payload, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
