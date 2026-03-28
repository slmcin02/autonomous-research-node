from __future__ import annotations

import argparse
import json

from services.orchestrator.research_artifacts import load_run_artifacts


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect winner survival report")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--artifacts-dir", default="artifacts")
    args = parser.parse_args()

    payload = load_run_artifacts(args.artifacts_dir, args.run_id).get("winner_survival_report", {})
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
