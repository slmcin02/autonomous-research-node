from __future__ import annotations

import argparse
import json
from pathlib import Path


def _load(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect archived research run artifacts")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--artifacts-dir", default="artifacts")
    args = parser.parse_args()

    run_dir = Path(args.artifacts_dir) / "runs" / args.run_id
    summary_file = run_dir / "run_summary.json"
    if not summary_file.exists():
        raise SystemExit(f"run summary not found: {summary_file}")

    summary = _load(str(summary_file))
    inspect_payload = {
        "run_id": summary.get("run_id"),
        "archive_id": summary.get("archive_id"),
        "claim_count": summary.get("claim_count"),
        "evidence_count": summary.get("evidence_count"),
        "hypothesis_count": summary.get("hypothesis_count"),
        "selected_hypothesis_id": summary.get("selected_hypothesis_id"),
        "artifact_schema_versions": summary.get("artifact_schema_versions"),
        "run_metadata": summary.get("run_metadata"),
        "node_progress": summary.get("node_progress"),
        "artifact_paths": summary.get("artifact_paths"),
        "revision_stage_enabled": "reviser" in summary.get("node_progress", []),
        "epistemic_scorecard": summary.get("epistemic_scorecard", {}),
        "cross_run_delta_summary": summary.get("cross_run_delta_summary", {}),
        "research_agenda": summary.get("research_agenda", {}),
        "program_summary": summary.get("program_summary", {}),
        "top_priority_action_queue": summary.get("top_priority_action_queue", []),
        "experiment_registry": summary.get("experiment_registry", {}),
        "experiment_queue": summary.get("experiment_queue", []),
        "experiment_program_summary": summary.get("experiment_program_summary", {}),
    }
    print(json.dumps(inspect_payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
