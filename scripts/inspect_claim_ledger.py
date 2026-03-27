from __future__ import annotations

import argparse
import json
from pathlib import Path


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect adjudicated claim ledger outputs for a research run")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--artifacts-dir", default="artifacts")
    args = parser.parse_args()

    run_dir = Path(args.artifacts_dir) / "runs" / args.run_id
    hypotheses = _load(run_dir / "hypotheses.json")
    final_result = _load(run_dir / "final_result.json")

    payload = {
        "run_id": args.run_id,
        "selected_hypothesis_id": final_result.get("selected_hypothesis_id"),
        "hypothesis_claim_ledgers": [
            {
                "hypothesis_id": h.get("hypothesis_id"),
                "adjudication": h.get("hypothesis_adjudication", {}),
                "claim_ledger": h.get("claim_ledger", []),
            }
            for h in hypotheses.get("hypotheses", [])
        ],
        "selected_claim_ledger": final_result.get("selected_claim_ledger", []),
        "epistemic_scorecard": final_result.get("epistemic_scorecard", {}),
    }
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
