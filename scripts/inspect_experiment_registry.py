from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect experiment registry for a run")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--artifacts-dir", default="artifacts")
    args = parser.parse_args()

    run_dir = Path(args.artifacts_dir) / "runs" / args.run_id
    registry_file = run_dir / "experiment_registry.json"
    if not registry_file.exists():
        raise SystemExit(f"experiment registry artifact not found: {registry_file}")
    payload = json.loads(registry_file.read_text(encoding="utf-8"))
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
