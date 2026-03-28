from __future__ import annotations

import argparse
import json
from pathlib import Path

RECOMMENDATION_RANK = {"hold": 0, "go_with_warnings": 1, "go": 2}
REQUIRED_FIELDS = {
    "run_id",
    "smoke_matrix_coverage",
    "smoke_matrix_pass_fail",
    "remaining_warnings",
    "remaining_non_blocking_cleanup_items",
    "final_operator_readiness_note",
    "final_release_recommendation",
}


def _load_latest_report(artifacts_dir: str) -> Path:
    report_dir = Path(artifacts_dir) / "release"
    candidates = sorted(report_dir.glob("*-release-polish-report.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not candidates:
        raise FileNotFoundError(f"No release polish reports found in {report_dir}")
    return candidates[0]


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect final release-polish report artifact.")
    parser.add_argument("--report", default=None, help="Optional explicit report path")
    parser.add_argument("--artifacts-dir", default="artifacts")
    parser.add_argument("--min-recommendation", choices=["hold", "go_with_warnings", "go"], default="hold")
    args = parser.parse_args()

    report_path = Path(args.report) if args.report else _load_latest_report(args.artifacts_dir)
    report = json.loads(report_path.read_text(encoding="utf-8"))
    missing = sorted(field for field in REQUIRED_FIELDS if field not in report)
    if missing:
        raise ValueError(f"Malformed release polish report: missing fields {missing}")

    payload = {
        "report_path": str(report_path),
        "run_id": report.get("run_id"),
        "final_release_recommendation": report.get("final_release_recommendation", "hold"),
        "final_operator_readiness_note": report.get("final_operator_readiness_note"),
        "smoke_matrix_pass_fail": report.get("smoke_matrix_pass_fail", {}),
        "remaining_warnings": report.get("remaining_warnings", []),
        "remaining_non_blocking_cleanup_items": report.get("remaining_non_blocking_cleanup_items", []),
    }
    print(json.dumps(payload, indent=2))

    current_rank = RECOMMENDATION_RANK.get(payload["final_release_recommendation"], 0)
    required_rank = RECOMMENDATION_RANK[args.min_recommendation]
    return 0 if current_rank >= required_rank else 1


if __name__ == "__main__":
    raise SystemExit(main())
