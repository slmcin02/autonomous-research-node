from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from services.orchestrator.experiment_registry import build_experiment_artifacts
from services.orchestrator.research_agenda import build_research_program_artifacts
from services.orchestrator.research_artifacts import load_run_artifacts


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate research-agenda artifacts for an existing run.")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--artifacts-dir", default="artifacts")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--write", action="store_true", help="Persist generated artifacts to the run directory.")
    args = parser.parse_args()

    artifacts = load_run_artifacts(args.artifacts_dir, args.run_id)
    final_result = artifacts.get("final_result", {})
    hypotheses = artifacts.get("hypotheses", {})
    if not final_result:
        raise SystemExit("final_result artifact required")

    generated = build_research_program_artifacts(
        run_id=args.run_id,
        selected_hypothesis_id=final_result.get("selected_hypothesis_id"),
        selected_claim_ledger=final_result.get("selected_claim_ledger", []),
        evidence_gap_records=final_result.get("evidence_gap_records", []),
        carryover_unresolved_items=final_result.get("carryover_unresolved_items", []),
        reused_prior_run_items=final_result.get("reused_prior_run_items", {}),
        prior_run_memory_snapshots=final_result.get("prior_run_memory_snapshots", []),
        adaptive_reasoning_summary=final_result.get("adaptive_reasoning_summary", {}),
        hypothesis_ranking=hypotheses.get("ranking", []),
        top_k=max(1, args.top_k),
    )
    experiment_generated = build_experiment_artifacts(
        run_id=args.run_id,
        selected_claim_ledger=final_result.get("selected_claim_ledger", []),
        evidence_gap_records=final_result.get("evidence_gap_records", []),
        carryover_unresolved_items=final_result.get("carryover_unresolved_items", []),
        reused_prior_run_items=final_result.get("reused_prior_run_items", {}),
        prior_run_memory_snapshots=final_result.get("prior_run_memory_snapshots", []),
        agenda_items=generated.get("agenda_items", {}).get("items", []),
        benchmark_results=artifacts.get("benchmark_results", {}),
        acceptance_gate_results=artifacts.get("acceptance_gate_results", {}),
        top_k=max(1, args.top_k),
    )
    generated = {**generated, **experiment_generated}
    schema_version = final_result.get("run_metadata", {}).get("artifact_schema_version")
    for payload in generated.values():
        payload["artifact_schema_version"] = schema_version

    if args.write:
        run_dir = Path(args.artifacts_dir) / "runs" / args.run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        for name, payload in generated.items():
            (run_dir / f"{name}.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print(json.dumps({"run_id": args.run_id, "generated": generated, "written": bool(args.write)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
