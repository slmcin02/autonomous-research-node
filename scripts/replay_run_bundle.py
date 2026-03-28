from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from services.api.routes.runs import create_run
from services.orchestrator.artifacts import write_run_artifact
from services.orchestrator.hardening import build_replay_report
from services.orchestrator.research_artifacts import load_run_artifacts, validate_all_artifacts
from services.orchestrator.state import RunRequest


def main() -> int:
    parser = argparse.ArgumentParser(description="Deterministically replay a prior run bundle")
    parser.add_argument("--source-run-id", required=True)
    parser.add_argument("--artifacts-dir", default="artifacts")
    parser.add_argument("--project-id", default=None)
    args = parser.parse_args()

    source = load_run_artifacts(args.artifacts_dir, args.source_run_id)
    if not source or "run_summary" not in source:
        report = build_replay_report(
            source_run_id=args.source_run_id,
            replay_run_id="unknown",
            compared_artifacts=[],
            source_artifacts={},
            replay_artifacts={},
            blocked_reason="source run bundle missing or run_summary absent",
        )
        print(json.dumps(report, indent=2))
        return 1

    source_errors = validate_all_artifacts(source)
    if source_errors:
        report = build_replay_report(
            source_run_id=args.source_run_id,
            replay_run_id="unknown",
            compared_artifacts=[e.artifact for e in source_errors],
            source_artifacts=source,
            replay_artifacts={},
            blocked_reason="source run bundle failed validation",
        )
        print(json.dumps(report, indent=2))
        return 1

    query = source.get("run_summary", {}).get("run_metadata", {}).get("query_snapshot", {}).get("query")
    project_id = args.project_id or source.get("run_summary", {}).get("run_metadata", {}).get("query_snapshot", {}).get("project_id")
    if not query:
        report = build_replay_report(
            source_run_id=args.source_run_id,
            replay_run_id="unknown",
            compared_artifacts=[],
            source_artifacts=source,
            replay_artifacts={},
            blocked_reason="source bundle missing query snapshot",
        )
        print(json.dumps(report, indent=2))
        return 1

    replay = create_run(RunRequest(query=query, project_id=project_id))
    replay_run_id = replay["run_id"]
    replay_bundle = load_run_artifacts(args.artifacts_dir, replay_run_id)
    compared = [
        "hypotheses",
        "evidence_package",
        "synthesis",
        "critique",
        "final_result",
        "run_summary",
        "performance_budget_report",
        "release_readiness_report",
    ]
    report = build_replay_report(
        source_run_id=args.source_run_id,
        replay_run_id=replay_run_id,
        compared_artifacts=compared,
        source_artifacts=source,
        replay_artifacts=replay_bundle,
    )
    write_run_artifact(args.artifacts_dir, replay_run_id, "replay_report", report)
    print(json.dumps(report, indent=2))
    return 0 if report.get("replay_status") in {"replay_match", "replay_drifted"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
