from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from services.orchestrator.research_artifacts import load_run_artifacts


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect adaptive readjudication deltas for a run.")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--artifacts-dir", default="artifacts")
    args = parser.parse_args()

    artifacts = load_run_artifacts(args.artifacts_dir, args.run_id)
    delta_artifact = artifacts.get("readjudication_deltas", {})
    deltas = delta_artifact.get("deltas", [])
    payload = {
        "run_id": args.run_id,
        "hypothesis_delta_count": len(deltas),
        "claims_changed": sum(
            1
            for row in deltas
            for claim_delta in row.get("claim_deltas", [])
            if claim_delta.get("change_type") != "no_material_change"
        ),
        "deltas": deltas,
    }
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
