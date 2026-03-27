from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from services.orchestrator.research_artifacts import (
    load_run_artifacts,
    validate_challenger_retrieval_results,
    validate_evidence_gap_records,
    validate_followup_retrieval_results,
    validate_readjudication_deltas,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate adaptive-reasoning artifacts for a run.")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--artifacts-dir", default="artifacts")
    args = parser.parse_args()

    artifacts = load_run_artifacts(args.artifacts_dir, args.run_id)
    checks = {
        "evidence_gap_records": validate_evidence_gap_records(artifacts.get("evidence_gap_records", {})),
        "followup_retrieval_results": validate_followup_retrieval_results(artifacts.get("followup_retrieval_results", {})),
        "challenger_retrieval_results": validate_challenger_retrieval_results(artifacts.get("challenger_retrieval_results", {})),
        "readjudication_deltas": validate_readjudication_deltas(artifacts.get("readjudication_deltas", {})),
    }
    payload = {
        "run_id": args.run_id,
        "ok": all(not errs for errs in checks.values()),
        "checks": checks,
    }
    print(json.dumps(payload, indent=2))
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
