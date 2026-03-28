from __future__ import annotations

import argparse
import json

from services.orchestrator.research_artifacts import load_run_artifacts, validate_all_artifacts

ADVERSARIAL_ARTIFACTS = {
    "adversarial_critic_report",
    "alternate_explanations",
    "anti_self_confirmation_report",
    "adversarial_score_summary",
    "winner_survival_report",
    "bundle",
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate adversarial artifacts for a run")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--artifacts-dir", default="artifacts")
    args = parser.parse_args()

    artifacts = load_run_artifacts(args.artifacts_dir, args.run_id)
    errors = [e for e in validate_all_artifacts(artifacts) if e.artifact in ADVERSARIAL_ARTIFACTS]
    print(
        json.dumps(
            {"run_id": args.run_id, "ok": not errors, "errors": [{"artifact": e.artifact, "message": e.message} for e in errors]}, indent=2
        )
    )
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
