from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from services.orchestrator.research_artifacts import load_run_artifacts, validate_all_artifacts  # noqa: I001


EXPERIMENT_ARTIFACTS = {
    "experiment_registry",
    "experiment_items",
    "claim_status_protocol",
    "upgrade_downgrade_rules",
    "experiment_queue",
    "experiment_program_summary",
}


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate experiment artifacts for a research run")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--artifacts-dir", default="artifacts")
    args = parser.parse_args()

    artifacts = load_run_artifacts(args.artifacts_dir, args.run_id)
    errors = [e for e in validate_all_artifacts(artifacts) if e.artifact in EXPERIMENT_ARTIFACTS or e.artifact == "bundle"]
    payload = {
        "run_id": args.run_id,
        "ok": not errors,
        "error_count": len(errors),
        "errors": [{"artifact": err.artifact, "message": err.message} for err in errors],
    }
    print(json.dumps(payload, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
