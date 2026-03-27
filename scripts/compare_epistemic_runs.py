from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.eval.epistemic_challenge import compare_challenge_runs  # noqa: E402


def _load_bundle(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare two epistemic challenge-set evaluation bundles")
    parser.add_argument("--left-bundle", required=True)
    parser.add_argument("--right-bundle", required=True)
    args = parser.parse_args()

    report = compare_challenge_runs(_load_bundle(args.left_bundle), _load_bundle(args.right_bundle))
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
