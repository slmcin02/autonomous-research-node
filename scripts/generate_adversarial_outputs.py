from __future__ import annotations

import argparse
import json

from services.orchestrator.adversarial import build_adversarial_bundle
from services.orchestrator.artifacts import write_run_artifact
from services.orchestrator.research_artifacts import load_run_artifacts

ARTIFACT_NAMES = (
    "adversarial_critic_report",
    "alternate_explanations",
    "anti_self_confirmation_report",
    "adversarial_score_summary",
    "winner_survival_report",
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate bounded adversarial artifacts from an existing run bundle")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--artifacts-dir", default="artifacts")
    parser.add_argument("--write", action="store_true", help="Write generated payloads into run artifact files")
    args = parser.parse_args()

    bundle = load_run_artifacts(args.artifacts_dir, args.run_id)
    hypotheses = bundle.get("hypotheses", {})
    final_result = bundle.get("final_result", {})
    if not hypotheses or not final_result:
        raise SystemExit(f"missing required run artifacts for {args.run_id}")

    outputs = build_adversarial_bundle(
        run_id=args.run_id,
        query=str(final_result.get("query", "")),
        hypotheses=list(hypotheses.get("hypotheses", [])),
        ranking=list(hypotheses.get("ranking", [])),
        selected_hypothesis_id=final_result.get("selected_hypothesis_id"),
        carryover_unresolved_items=list(bundle.get("carryover_unresolved_items", {}).get("items", [])),
        evidence_gap_records=list(bundle.get("evidence_gap_records", {}).get("records", [])),
        artifact_schema_version=str(final_result.get("artifact_schema_versions", {}).get("final_result", "unknown")),
    )

    if args.write:
        for name in ARTIFACT_NAMES:
            write_run_artifact(args.artifacts_dir, args.run_id, name, outputs[name])

    print(json.dumps({"run_id": args.run_id, "generated_artifacts": list(ARTIFACT_NAMES), "write": args.write}, indent=2))


if __name__ == "__main__":
    main()
