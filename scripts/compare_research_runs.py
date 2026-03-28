from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from services.eval.benchmark_governance import compare_benchmark_bundles
from services.orchestrator.mode_parity import mode_quality_delta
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
    payload = {
        "left_run_id": args.left_run_id,
        "right_run_id": args.right_run_id,
        **report,
        "operator_summary": {
            "identical": report.get("is_identical", False),
            "changed_artifact_count": len(report.get("changed_artifacts", [])),
            "changed_artifacts_preview": report.get("changed_artifacts", [])[:12],
        },
        "mode_quality_delta": mode_quality_delta(left, right),
        "left_readiness": left.get("real_mode_readiness_report", {}).get("readiness", "unknown"),
        "right_readiness": right.get("real_mode_readiness_report", {}).get("readiness", "unknown"),
        "left_parity_status": left.get("structural_parity_report", {}).get("status", "unknown"),
        "right_parity_status": right.get("structural_parity_report", {}).get("status", "unknown"),
        "replay_outcome_compare": {
            "left": left.get("replay_report", {}).get("replay_status"),
            "right": right.get("replay_report", {}).get("replay_status"),
        },
        "recovery_outcome_compare": {
            "left": left.get("recovery_report", {}).get("failure_modes", []),
            "right": right.get("recovery_report", {}).get("failure_modes", []),
        },
        "bundle_manifest_compare": {
            "left_tracked": left.get("artifact_bundle_manifest", {}).get("tracked_count"),
            "right_tracked": right.get("artifact_bundle_manifest", {}).get("tracked_count"),
        },
        "schema_version_compare": {
            "left_registry": len(left.get("schema_version_registry", {}).get("registry", [])),
            "right_registry": len(right.get("schema_version_registry", {}).get("registry", [])),
        },
        "performance_budget_compare": {
            "left_flags": left.get("performance_budget_report", {}).get("budget_flags", {}),
            "right_flags": right.get("performance_budget_report", {}).get("budget_flags", {}),
        },
        "release_readiness_compare": {
            "left": left.get("release_readiness_report", {}).get("release_status"),
            "right": right.get("release_readiness_report", {}).get("release_status"),
        },
        "benchmark_bundle_compare": compare_benchmark_bundles(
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
        ),
    }
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
