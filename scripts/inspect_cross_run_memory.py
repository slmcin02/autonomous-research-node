from __future__ import annotations

import argparse
import json
from pathlib import Path


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect cross-run reuse and carryover artifacts")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--artifacts-dir", default="artifacts")
    args = parser.parse_args()

    run_dir = Path(args.artifacts_dir) / "runs" / args.run_id
    reused = _load(run_dir / "reused_prior_run_items.json") if (run_dir / "reused_prior_run_items.json").exists() else {}
    carryover = _load(run_dir / "carryover_unresolved_items.json") if (run_dir / "carryover_unresolved_items.json").exists() else {}
    delta = _load(run_dir / "cross_run_delta_summary.json") if (run_dir / "cross_run_delta_summary.json").exists() else {}

    payload = {
        "run_id": args.run_id,
        "source_run_ids": reused.get("source_run_ids", []),
        "reused_hypotheses": len(reused.get("seed_hypotheses", [])),
        "watchlist_unresolved_claims": len(reused.get("watchlist_unresolved_claims", [])),
        "carryover_items": len(carryover.get("items", [])),
        "resolved_carryover": len([row for row in carryover.get("items", []) if row.get("carryover_status") == "resolved"]),
        "delta_summary": delta,
    }
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
