from __future__ import annotations

import argparse
import json
from pathlib import Path


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect research-agenda artifacts")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--artifacts-dir", default="artifacts")
    parser.add_argument("--limit", type=int, default=10)
    args = parser.parse_args()

    run_dir = Path(args.artifacts_dir) / "runs" / args.run_id
    agenda = _load(run_dir / "research_agenda.json")
    items = _load(run_dir / "agenda_items.json")
    summary = _load(run_dir / "program_summary.json")

    top_items = sorted(items.get("items", []), key=lambda row: float(row.get("priority_score", 0.0)), reverse=True)[: max(1, args.limit)]
    payload = {
        "run_id": args.run_id,
        "item_count": agenda.get("item_count", len(items.get("items", []))),
        "source_run_ids": agenda.get("source_run_ids", []),
        "top_items": top_items,
        "program_summary": summary,
    }
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
