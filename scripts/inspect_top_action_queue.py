from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect top-priority action queue for a run")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--artifacts-dir", default="artifacts")
    args = parser.parse_args()

    run_dir = Path(args.artifacts_dir) / "runs" / args.run_id
    queue_file = run_dir / "top_priority_action_queue.json"
    if not queue_file.exists():
        raise SystemExit(f"queue artifact not found: {queue_file}")
    payload = json.loads(queue_file.read_text(encoding="utf-8"))
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
