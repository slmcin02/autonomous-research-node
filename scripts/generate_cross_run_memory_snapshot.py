from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from services.orchestrator.cross_run_memory import build_cross_run_memory_snapshot
from services.orchestrator.research_artifacts import load_run_artifacts


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate cross-run memory snapshot from archived run artifacts")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--artifacts-dir", default="artifacts")
    args = parser.parse_args()

    artifacts = load_run_artifacts(args.artifacts_dir, args.run_id)
    payload = build_cross_run_memory_snapshot(
        run_id=args.run_id,
        hypotheses=artifacts.get("hypotheses", {}),
        final_result=artifacts.get("final_result", {}),
    )
    output = Path(args.artifacts_dir) / "runs" / args.run_id / "cross_run_memory_snapshot.json"
    output.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps({"run_id": args.run_id, "output": str(output)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
