from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from services.orchestrator.research_artifacts import compare_runs_payload, load_run_artifacts

EXPERIMENT_ARTIFACTS = {
    "experiment_registry",
    "experiment_items",
    "claim_status_protocol",
    "upgrade_downgrade_rules",
    "experiment_queue",
    "experiment_program_summary",
}


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare experiment bundle outputs between two runs")
    parser.add_argument("--left-run-id", required=True)
    parser.add_argument("--right-run-id", required=True)
    parser.add_argument("--artifacts-dir", default="artifacts")
    args = parser.parse_args()

    left = load_run_artifacts(args.artifacts_dir, args.left_run_id)
    right = load_run_artifacts(args.artifacts_dir, args.right_run_id)
    report = compare_runs_payload(left, right)

    changed = [name for name in report.get("changed_artifacts", []) if name in EXPERIMENT_ARTIFACTS]
    payload = {
        "left_run_id": args.left_run_id,
        "right_run_id": args.right_run_id,
        "changed_experiment_artifacts": changed,
        "experiment_highlights": {name: report.get("highlights", {}).get(name, {}) for name in changed},
    }
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
