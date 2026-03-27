from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from services.eval.benchmark_governance import compare_benchmark_bundles
from services.orchestrator.research_artifacts import load_run_artifacts


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare benchmark bundles across runs.")
    parser.add_argument("--left-run-id", required=True)
    parser.add_argument("--right-run-id", required=True)
    parser.add_argument("--artifacts-dir", default="artifacts")
    args = parser.parse_args()
    left = load_run_artifacts(args.artifacts_dir, args.left_run_id)
    right = load_run_artifacts(args.artifacts_dir, args.right_run_id)
    report = compare_benchmark_bundles(
        {
            "run_id": args.left_run_id,
            "benchmark_results": left.get("benchmark_results", {}),
            "acceptance_gate_results": left.get("acceptance_gate_results", {}),
            "promotion_decision_report": left.get("promotion_decision_report", {}),
            "trust_signal_summary": left.get("trust_signal_summary", {}),
        },
        {
            "run_id": args.right_run_id,
            "benchmark_results": right.get("benchmark_results", {}),
            "acceptance_gate_results": right.get("acceptance_gate_results", {}),
            "promotion_decision_report": right.get("promotion_decision_report", {}),
            "trust_signal_summary": right.get("trust_signal_summary", {}),
        },
    )
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
