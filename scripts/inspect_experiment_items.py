from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect experiment items for a run")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--artifacts-dir", default="artifacts")
    parser.add_argument("--limit", type=int, default=10)
    args = parser.parse_args()

    run_dir = Path(args.artifacts_dir) / "runs" / args.run_id
    items_file = run_dir / "experiment_items.json"
    if not items_file.exists():
        raise SystemExit(f"experiment items artifact not found: {items_file}")
    payload = json.loads(items_file.read_text(encoding="utf-8"))
    items = sorted(payload.get("items", []), key=lambda row: float(row.get("priority_score", 0.0)), reverse=True)
    print(json.dumps({"run_id": args.run_id, "item_count": len(items), "top_items": items[: max(1, args.limit)]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
