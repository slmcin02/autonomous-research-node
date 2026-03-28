from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from services.orchestrator.research_artifacts import load_run_artifacts

REPORTS = {
    "recovery": "recovery_report",
    "performance": "performance_budget_report",
    "release": "release_readiness_report",
    "bundle": "artifact_bundle_manifest",
    "schema": "schema_version_registry",
    "replay": "replay_report",
}


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect hardening artifacts for a run")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--report", choices=sorted(REPORTS), required=True)
    parser.add_argument("--artifacts-dir", default="artifacts")
    args = parser.parse_args()

    artifacts = load_run_artifacts(args.artifacts_dir, args.run_id)
    key = REPORTS[args.report]
    payload = artifacts.get(key)
    if payload is None:
        print(json.dumps({"error": f"{key} not found", "run_id": args.run_id}, indent=2))
        return 1
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
