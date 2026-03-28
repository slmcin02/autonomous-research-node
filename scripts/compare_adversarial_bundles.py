from __future__ import annotations

import argparse
import json

from services.orchestrator.research_artifacts import compare_runs_payload, load_run_artifacts

ADVERSARIAL_ARTIFACTS = {
    "adversarial_critic_report",
    "alternate_explanations",
    "anti_self_confirmation_report",
    "adversarial_score_summary",
    "winner_survival_report",
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare adversarial artifact bundles between two runs")
    parser.add_argument("--left-run-id", required=True)
    parser.add_argument("--right-run-id", required=True)
    parser.add_argument("--artifacts-dir", default="artifacts")
    args = parser.parse_args()

    left = load_run_artifacts(args.artifacts_dir, args.left_run_id)
    right = load_run_artifacts(args.artifacts_dir, args.right_run_id)
    report = compare_runs_payload(left, right)
    changed = [name for name in report.get("changed_artifacts", []) if name in ADVERSARIAL_ARTIFACTS]
    out = {
        "left_run_id": args.left_run_id,
        "right_run_id": args.right_run_id,
        "changed_adversarial_artifacts": changed,
        "highlights": {name: report.get("highlights", {}).get(name, {}) for name in changed},
    }
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
