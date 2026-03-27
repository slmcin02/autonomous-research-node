from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.eval.epistemic_artifact_contracts import validate_epistemic_eval_bundle  # noqa: E402
from services.eval.epistemic_challenge import load_challenge_fixtures, run_challenge_suite  # noqa: E402

DEFAULT_FIXTURES = ROOT / "benchmarks" / "challenge_sets" / "epistemic_fallback_challenges.json"
DEFAULT_OUTPUT_DIR = ROOT / "artifacts" / "eval" / "epistemic"


def main() -> int:
    parser = argparse.ArgumentParser(description="Run fallback epistemic challenge-set and stress suite")
    parser.add_argument("--fixtures", default=str(DEFAULT_FIXTURES))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--suite-id", default=None)
    args = parser.parse_args()

    fixtures = load_challenge_fixtures(args.fixtures)
    payload = run_challenge_suite(fixtures, suite_id=args.suite_id)

    errors = validate_epistemic_eval_bundle(payload)
    if errors:
        print(json.dumps({"ok": False, "errors": errors}, indent=2))
        return 1

    out_dir = Path(args.output_dir) / payload["suite_id"]
    out_dir.mkdir(parents=True, exist_ok=True)
    files = {
        "challenge_set_results": out_dir / "challenge_set_results.json",
        "calibration_summary": out_dir / "calibration_summary.json",
        "stress_test_summary": out_dir / "stress_test_summary.json",
        "epistemic_eval_bundle": out_dir / "epistemic_eval_bundle.json",
    }
    for key, path in files.items():
        path.write_text(json.dumps(payload if key == "epistemic_eval_bundle" else payload[key], indent=2), encoding="utf-8")

    print(
        json.dumps(
            {
                "ok": True,
                "suite_id": payload["suite_id"],
                "all_expected_checks_passed": payload["challenge_set_results"]["all_expected_checks_passed"],
                "stress_tests_passed": payload["stress_test_summary"]["passed"],
                "artifacts": {name: str(path) for name, path in files.items()},
            },
            indent=2,
        )
    )
    return 0 if payload["challenge_set_results"]["all_expected_checks_passed"] and payload["stress_test_summary"]["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
