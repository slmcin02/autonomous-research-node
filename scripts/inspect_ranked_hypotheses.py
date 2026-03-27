from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect ranked hypotheses for a research run")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--artifacts-dir", default="artifacts")
    args = parser.parse_args()

    hypothesis_file = Path(args.artifacts_dir) / "runs" / args.run_id / "hypotheses.json"
    if not hypothesis_file.exists():
        raise SystemExit(f"hypotheses artifact not found: {hypothesis_file}")

    payload = json.loads(hypothesis_file.read_text(encoding="utf-8"))
    output = {
        "run_id": payload.get("run_id"),
        "selected_hypothesis_id": payload.get("selected_hypothesis_id"),
        "ranking": payload.get("ranking", []),
        "hypothesis_count": len(payload.get("hypotheses", [])),
    }
    print(json.dumps(output, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
