from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from services.orchestrator.research_artifacts import compare_runs_payload, load_run_artifacts


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare two archived research runs.")
    parser.add_argument("--left-run-id", required=True)
    parser.add_argument("--right-run-id", required=True)
    parser.add_argument("--artifacts-dir", default="artifacts")
    args = parser.parse_args()

    left = load_run_artifacts(args.artifacts_dir, args.left_run_id)
    right = load_run_artifacts(args.artifacts_dir, args.right_run_id)
    report = compare_runs_payload(left, right)
    payload = {"left_run_id": args.left_run_id, "right_run_id": args.right_run_id, **report}
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
