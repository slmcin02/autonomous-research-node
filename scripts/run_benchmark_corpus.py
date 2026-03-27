from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from services.eval.benchmark_governance import (
    build_promotion_decision_report,
    build_trust_signal_summary,
    evaluate_acceptance_gates,
    evaluate_benchmark_corpus,
    load_benchmark_corpus,
)
from services.orchestrator.research_artifacts import load_run_artifacts


def main() -> int:
    parser = argparse.ArgumentParser(description="Run benchmark corpus against a run artifact bundle.")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--artifacts-dir", default="artifacts")
    parser.add_argument(
        "--corpus",
        default="benchmarks/corpus/phase2j_elite_benchmark_corpus.json",
        help="Path to benchmark corpus manifest.",
    )
    args = parser.parse_args()

    artifacts = load_run_artifacts(args.artifacts_dir, args.run_id)
    corpus = load_benchmark_corpus(args.corpus)
    benchmark_results = evaluate_benchmark_corpus(corpus_manifest=corpus, artifacts=artifacts)
    gate_results = evaluate_acceptance_gates(artifacts=artifacts, benchmark_results=benchmark_results, artifact_validation_errors=[])
    trust = build_trust_signal_summary(artifacts=artifacts, benchmark_results=benchmark_results, gate_results=gate_results)
    promotion = build_promotion_decision_report(
        artifacts=artifacts,
        benchmark_results=benchmark_results,
        gate_results=gate_results,
        trust_signals=trust,
    )
    payload = {
        "run_id": args.run_id,
        "corpus": args.corpus,
        "benchmark_results": benchmark_results,
        "acceptance_gate_results": gate_results,
        "trust_signal_summary": trust,
        "promotion_decision_report": promotion,
    }
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
