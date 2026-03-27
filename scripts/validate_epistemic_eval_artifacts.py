from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.eval.epistemic_artifact_contracts import validate_epistemic_eval_bundle  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate epistemic challenge/evaluation artifacts")
    parser.add_argument("--bundle", required=True, help="Path to epistemic_eval_bundle.json")
    args = parser.parse_args()

    payload = json.loads(Path(args.bundle).read_text(encoding="utf-8"))
    errors = validate_epistemic_eval_bundle(payload)
    print(json.dumps({"ok": not errors, "errors": errors, "bundle": args.bundle}, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
