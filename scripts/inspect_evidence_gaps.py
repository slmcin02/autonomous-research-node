from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from services.orchestrator.research_artifacts import load_run_artifacts


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect adaptive evidence-gap records for a run.")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--artifacts-dir", default="artifacts")
    args = parser.parse_args()

    artifacts = load_run_artifacts(args.artifacts_dir, args.run_id)
    gap_artifact = artifacts.get("evidence_gap_records", {})
    records = gap_artifact.get("records", [])
    payload = {
        "run_id": args.run_id,
        "total_gaps": len(records),
        "gap_types": sorted({row.get("gap_type") for row in records if isinstance(row, dict)}),
        "records": records,
    }
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
