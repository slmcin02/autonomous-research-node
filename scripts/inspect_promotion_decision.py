from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from services.orchestrator.research_artifacts import load_run_artifacts


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect acceptance gates and promotion decision for a run.")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--artifacts-dir", default="artifacts")
    args = parser.parse_args()
    artifacts = load_run_artifacts(args.artifacts_dir, args.run_id)
    payload = {
        "run_id": args.run_id,
        "acceptance_gate_results": artifacts.get("acceptance_gate_results", {}),
        "promotion_decision_report": artifacts.get("promotion_decision_report", {}),
        "trust_signal_summary": artifacts.get("trust_signal_summary", {}),
    }
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
