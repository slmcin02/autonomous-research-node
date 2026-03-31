from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from services.orchestrator.research_artifacts import compare_runs_payload, load_run_artifacts, validate_all_artifacts

CANONICAL_CONFIDENCE_LADDER = [
    "proven",
    "strongly_supported",
    "moderately_supported",
    "speculative",
    "contradicted",
    "insufficient_evidence",
]


def _print(payload: dict) -> None:
    print(json.dumps(payload, indent=2))


def main() -> int:
    parser = argparse.ArgumentParser(description="Operator control-plane inspection and validation tools")
    sub = parser.add_subparsers(dest="cmd", required=True)

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--artifacts-dir", default="artifacts")

    p_registry = sub.add_parser("registry", parents=[common])
    p_registry.add_argument("--run-id", default=None)

    p_resumable = sub.add_parser("resumable", parents=[common])
    p_resumable.add_argument("--run-id", default=None)

    p_review = sub.add_parser("review", parents=[common])
    p_review.add_argument("--run-id", default=None)

    p_promo = sub.add_parser("promotion", parents=[common], aliases=["promote"])
    p_promo.add_argument("--run-id", required=True)

    p_validate = sub.add_parser("validate", parents=[common], aliases=["check"])
    p_validate.add_argument("--run-id", required=True)

    p_compare = sub.add_parser("compare", parents=[common], aliases=["regression"])
    p_compare.add_argument("--left-run-id", required=True)
    p_compare.add_argument("--right-run-id", required=True)

    p_release = sub.add_parser("release", parents=[common], aliases=["inspect-release"])
    p_release.add_argument("--run-id", required=True)

    p_compat = sub.add_parser("compatibility", parents=[common], aliases=["inspect-compatibility"])
    p_compat.add_argument("--run-id", required=True)

    p_canon = sub.add_parser("canonical-map", parents=[common], aliases=["inspect-canonical"])
    p_canon.add_argument("--run-id", required=True)

    p_workflow = sub.add_parser("workflow", parents=[common], aliases=["inspect-workflow"])
    p_workflow.add_argument("--run-id", required=True)

    p_confidence = sub.add_parser("confidence-status", parents=[common], aliases=["confidence"])
    p_confidence.add_argument("--run-id", default=None)

    args = parser.parse_args()

    if args.cmd == "registry":
        registry_path = Path(args.artifacts_dir) / "run_registry.json"
        payload = json.loads(registry_path.read_text(encoding="utf-8")) if registry_path.exists() else {"runs": []}
        if args.run_id:
            payload = {**payload, "runs": [row for row in payload.get("runs", []) if row.get("run_id") == args.run_id]}
        _print(payload)
        return 0

    if args.cmd == "resumable":
        if args.run_id:
            artifacts = load_run_artifacts(args.artifacts_dir, args.run_id)
            _print({"run_id": args.run_id, "resumability_report": artifacts.get("resumability_report", {})})
            return 0
        registry_path = Path(args.artifacts_dir) / "run_registry.json"
        payload = json.loads(registry_path.read_text(encoding="utf-8")) if registry_path.exists() else {"runs": []}
        resumable = [row for row in payload.get("runs", []) if row.get("resumability_status") == "resumable"]
        _print({"count": len(resumable), "runs": resumable})
        return 0

    if args.cmd == "review":
        if args.run_id:
            artifacts = load_run_artifacts(args.artifacts_dir, args.run_id)
            _print({"run_id": args.run_id, "review_packet": artifacts.get("review_packet", {})})
            return 0
        queue_path = Path(args.artifacts_dir) / "review_queue.json"
        payload = json.loads(queue_path.read_text(encoding="utf-8")) if queue_path.exists() else {"items": []}
        _print(payload)
        return 0

    if args.cmd in {"promotion", "promote"}:
        artifacts = load_run_artifacts(args.artifacts_dir, args.run_id)
        _print(
            {
                "run_id": args.run_id,
                "promotion_decision_report": artifacts.get("promotion_decision_report", {}),
                "promotion_execution_report": artifacts.get("promotion_execution_report", {}),
            }
        )
        return 0

    if args.cmd in {"validate", "check"}:
        artifacts = load_run_artifacts(args.artifacts_dir, args.run_id)
        errors = validate_all_artifacts(artifacts)
        _print({"run_id": args.run_id, "ok": not errors, "errors": [{"artifact": e.artifact, "message": e.message} for e in errors]})
        return 0 if not errors else 1

    if args.cmd in {"compare", "regression"}:
        left = load_run_artifacts(args.artifacts_dir, args.left_run_id)
        right = load_run_artifacts(args.artifacts_dir, args.right_run_id)
        base = compare_runs_payload(left, right)
        registry_path = Path(args.artifacts_dir) / "run_registry.json"
        registry = json.loads(registry_path.read_text(encoding="utf-8")) if registry_path.exists() else {"runs": []}
        reg_map = {row.get("run_id"): row for row in registry.get("runs", []) if isinstance(row, dict)}
        left_row = reg_map.get(args.left_run_id, {})
        right_row = reg_map.get(args.right_run_id, {})
        base["operator_differences"] = {
            "lifecycle_state": {"left": left_row.get("lifecycle_state"), "right": right_row.get("lifecycle_state")},
            "review_status": {"left": left_row.get("review_status"), "right": right_row.get("review_status")},
            "resumability_status": {"left": left_row.get("resumability_status"), "right": right_row.get("resumability_status")},
            "promotion_execution_status": {
                "left": left_row.get("promotion_execution_status"),
                "right": right_row.get("promotion_execution_status"),
            },
            "newly_blocked": bool(left_row.get("lifecycle_state") != "blocked" and right_row.get("lifecycle_state") == "blocked"),
            "newly_promotable": bool(
                left_row.get("promotion_decision") not in {"promotable", "fallback_only_promotable"}
                and right_row.get("promotion_decision") in {"promotable", "fallback_only_promotable"}
            ),
        }
        _print(base)
        return 0

    if args.cmd in {"release", "inspect-release"}:
        artifacts = load_run_artifacts(args.artifacts_dir, args.run_id)
        _print({"run_id": args.run_id, "release_candidate_report": artifacts.get("release_candidate_report", {})})
        return 0

    if args.cmd in {"compatibility", "inspect-compatibility"}:
        artifacts = load_run_artifacts(args.artifacts_dir, args.run_id)
        _print({"run_id": args.run_id, "compatibility_check_report": artifacts.get("compatibility_check_report", {})})
        return 0

    if args.cmd in {"canonical-map", "inspect-canonical"}:
        artifacts = load_run_artifacts(args.artifacts_dir, args.run_id)
        _print({"run_id": args.run_id, "canonical_field_map": artifacts.get("canonical_field_map", {})})
        return 0

    if args.cmd in {"workflow", "inspect-workflow"}:
        artifacts = load_run_artifacts(args.artifacts_dir, args.run_id)
        _print({"run_id": args.run_id, "operator_workflow_summary": artifacts.get("operator_workflow_summary", {})})
        return 0

    if args.cmd in {"confidence-status", "confidence"}:
        run_id = args.run_id
        if not run_id:
            registry_path = Path(args.artifacts_dir) / "run_registry.json"
            payload = json.loads(registry_path.read_text(encoding="utf-8")) if registry_path.exists() else {"runs": []}
            runs = [row for row in payload.get("runs", []) if isinstance(row, dict) and row.get("run_id")]
            run_id = runs[-1]["run_id"] if runs else None
        if not run_id:
            _print({"ok": False, "error": "no runs available", "next_action": "Run make run or provide --run-id"})
            return 1
        artifacts = load_run_artifacts(args.artifacts_dir, run_id)
        confidence = artifacts.get("confidence_assessment_report", {})
        continuation = artifacts.get("research_continuation_decision", {})
        synthesis = artifacts.get("cross_domain_synthesis_report", {})
        claims = list(confidence.get("claims", []))
        tier_counts: dict[str, int] = {}
        for row in claims:
            tier = str(row.get("confidence_tier", "unknown"))
            if tier == "weakly_supported":
                tier = "moderately_supported"
            tier_counts[tier] = tier_counts.get(tier, 0) + 1
        normalized_tier_counts = {tier: tier_counts.get(tier, 0) for tier in CANONICAL_CONFIDENCE_LADDER}
        recommendations = [
            row.get("recommended_next_action")
            for row in continuation.get("claims", [])
            if isinstance(row, dict) and row.get("recommended_next_action")
        ]
        payload = {
            "ok": True,
            "run_id": run_id,
            "confidence_ladder": CANONICAL_CONFIDENCE_LADDER,
            "confidence_tier_counts": normalized_tier_counts,
            "strongly_supported_claim_ids": [row.get("claim_id") for row in claims if row.get("confidence_tier") == "strongly_supported"],
            "speculative_claim_ids": [row.get("claim_id") for row in claims if row.get("confidence_tier") == "speculative"],
            "contradicted_claim_ids": [row.get("claim_id") for row in claims if row.get("confidence_tier") == "contradicted"],
            "continuation_summary": {
                "continue_research_count": sum(
                    1 for row in continuation.get("claims", []) if isinstance(row, dict) and row.get("continue_research") is True
                ),
                "require_stronger_verification_count": sum(
                    1
                    for row in continuation.get("claims", [])
                    if isinstance(row, dict) and row.get("require_stronger_verification") is True
                ),
                "flag_adversarial_followup_count": sum(
                    1
                    for row in continuation.get("claims", [])
                    if isinstance(row, dict) and row.get("flag_adversarial_followup") is True
                ),
                "recommended_next_actions": recommendations[:10],
            },
            "operator_summary": {
                "proven": normalized_tier_counts["proven"],
                "strongly_supported": normalized_tier_counts["strongly_supported"],
                "moderately_supported": normalized_tier_counts["moderately_supported"],
                "speculative": normalized_tier_counts["speculative"],
                "contradicted": normalized_tier_counts["contradicted"],
                "insufficient_evidence": normalized_tier_counts["insufficient_evidence"],
                "continue_research_recommended": normalized_tier_counts["strongly_supported"] > 0
                or normalized_tier_counts["moderately_supported"] > 0,
                "next_research_actions": recommendations[:5],
            },
            "cross_domain_overview": {
                "claim_count": len(synthesis.get("claims", [])),
                "proof_level_count": sum(
                    1
                    for row in synthesis.get("claims", [])
                    if isinstance(row, dict) and row.get("confidence_classification") == "proof_level"
                ),
                "high_confidence_support_count": sum(
                    1
                    for row in synthesis.get("claims", [])
                    if isinstance(row, dict) and row.get("confidence_classification") == "high_confidence_support"
                ),
                "only_suggestive_count": sum(
                    1
                    for row in synthesis.get("claims", [])
                    if isinstance(row, dict) and row.get("confidence_classification") == "only_suggestive"
                ),
            },
        }
        summary_path = Path(args.artifacts_dir) / "runs" / run_id / "confidence_continuation_summary.json"
        summary_path.parent.mkdir(parents=True, exist_ok=True)
        summary_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        payload["summary_artifact_path"] = str(summary_path)
        _print(payload)
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
