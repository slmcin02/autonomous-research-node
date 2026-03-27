from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from services.eval.benchmark_governance import (
    validate_acceptance_gate_results,
    validate_benchmark_corpus_manifest,
    validate_benchmark_results,
    validate_promotion_decision_report,
    validate_trust_signal_summary,
)
from services.orchestrator.research_artifacts import load_run_artifacts


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate benchmark/governance artifacts for a run.")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--artifacts-dir", default="artifacts")
    args = parser.parse_args()
    artifacts = load_run_artifacts(args.artifacts_dir, args.run_id)
    validators = {
        "benchmark_corpus_manifest": validate_benchmark_corpus_manifest,
        "benchmark_results": validate_benchmark_results,
        "acceptance_gate_results": validate_acceptance_gate_results,
        "promotion_decision_report": validate_promotion_decision_report,
        "trust_signal_summary": validate_trust_signal_summary,
    }
    errors: list[dict[str, str]] = []
    for name, validator in validators.items():
        payload = artifacts.get(name, {})
        for message in validator(payload):
            errors.append({"artifact": name, "message": message})
    result = {"run_id": args.run_id, "ok": not errors, "errors": errors}
    print(json.dumps(result, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
