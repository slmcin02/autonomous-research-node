from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from services.orchestrator.research_artifacts import load_run_artifacts, validate_all_artifacts


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate a research run artifact bundle.")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--artifacts-dir", default="artifacts")
    args = parser.parse_args()

    artifacts = load_run_artifacts(args.artifacts_dir, args.run_id)
    errors = validate_all_artifacts(artifacts)
    payload = {
        "run_id": args.run_id,
        "artifacts_dir": args.artifacts_dir,
        "artifact_count": len(artifacts),
        "ok": not errors,
        "errors": [{"artifact": err.artifact, "message": err.message} for err in errors],
    }
    print(json.dumps(payload, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
