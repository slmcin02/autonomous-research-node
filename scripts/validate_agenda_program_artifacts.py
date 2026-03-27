from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from services.orchestrator.research_artifacts import load_run_artifacts, validate_all_artifacts


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate agenda/program artifacts for a run")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--artifacts-dir", default="artifacts")
    args = parser.parse_args()

    artifacts = load_run_artifacts(args.artifacts_dir, args.run_id)
    errors = [
        {"artifact": e.artifact, "message": e.message}
        for e in validate_all_artifacts(artifacts)
        if e.artifact in {
            "research_agenda",
            "agenda_items",
            "agenda_priority_scores",
            "program_summary",
            "persistent_carryover_items",
            "top_priority_action_queue",
            "bundle",
        }
    ]
    payload = {
        "run_id": args.run_id,
        "ok": not errors,
        "errors": errors,
    }
    print(json.dumps(payload, indent=2))
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
