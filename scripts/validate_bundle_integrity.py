from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from services.orchestrator.hardening import evaluate_manifest_integrity
from services.orchestrator.research_artifacts import load_run_artifacts


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate artifact bundle integrity from artifact_bundle_manifest")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--artifacts-dir", default="artifacts")
    args = parser.parse_args()

    artifacts = load_run_artifacts(args.artifacts_dir, args.run_id)
    manifest = artifacts.get("artifact_bundle_manifest", {})
    if not manifest:
        print(json.dumps({"ok": False, "error": "artifact_bundle_manifest not found", "run_id": args.run_id}, indent=2))
        return 1
    result = evaluate_manifest_integrity(manifest)
    result["run_id"] = args.run_id
    print(json.dumps(result, indent=2))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
