from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from services.orchestrator.mode_parity import build_structural_parity_report, mode_quality_delta
from services.orchestrator.research_artifacts import load_run_artifacts, validate_all_artifacts


def _print(payload: dict) -> None:
    print(json.dumps(payload, indent=2))


def command_manifest(args: argparse.Namespace) -> int:
    artifacts = load_run_artifacts(args.artifacts_dir, args.run_id)
    manifest = artifacts.get("mode_capability_manifest", {})
    _print(manifest)
    return 0 if manifest else 1


def command_contracts(args: argparse.Namespace) -> int:
    artifacts = load_run_artifacts(args.artifacts_dir, args.run_id)
    payload = artifacts.get("adapter_contract_results", {})
    _print(payload)
    return 0 if payload.get("overall_ok") else 1


def command_parity(args: argparse.Namespace) -> int:
    artifacts = load_run_artifacts(args.artifacts_dir, args.run_id)
    report = artifacts.get("structural_parity_report") or build_structural_parity_report(
        run_id=args.run_id,
        artifact_schema_version=artifacts.get("final_result", {}).get("artifact_schema_versions", {}).get("final_result", "unknown"),
        artifacts=artifacts,
    )
    _print(report)
    return 0 if report.get("status") == "ok" else 1


def command_readiness(args: argparse.Namespace) -> int:
    artifacts = load_run_artifacts(args.artifacts_dir, args.run_id)
    payload = artifacts.get("real_mode_readiness_report", {})
    _print(payload)
    return 0 if payload else 1


def command_compare(args: argparse.Namespace) -> int:
    left = load_run_artifacts(args.artifacts_dir, args.left_run_id)
    right = load_run_artifacts(args.artifacts_dir, args.right_run_id)
    payload = {
        "left_run_id": args.left_run_id,
        "right_run_id": args.right_run_id,
        "quality_delta": mode_quality_delta(left, right),
        "left_readiness": left.get("real_mode_readiness_report", {}).get("readiness"),
        "right_readiness": right.get("real_mode_readiness_report", {}).get("readiness"),
        "left_parity_status": left.get("structural_parity_report", {}).get("status"),
        "right_parity_status": right.get("structural_parity_report", {}).get("status"),
    }
    _print(payload)
    return 0


def command_validate_bundle(args: argparse.Namespace) -> int:
    artifacts = load_run_artifacts(args.artifacts_dir, args.run_id)
    errors = validate_all_artifacts(artifacts)
    payload = {
        "run_id": args.run_id,
        "ok": not errors,
        "errors": [{"artifact": e.artifact, "message": e.message} for e in errors],
    }
    _print(payload)
    return 0 if not errors else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Mode parity and adapter contract tooling")
    sub = parser.add_subparsers(dest="command", required=True)

    for name in ("manifest", "contracts", "parity", "readiness", "validate-bundle"):
        p = sub.add_parser(name)
        p.add_argument("--run-id", required=True)
        p.add_argument("--artifacts-dir", default="artifacts")

    compare = sub.add_parser("compare")
    compare.add_argument("--left-run-id", required=True)
    compare.add_argument("--right-run-id", required=True)
    compare.add_argument("--artifacts-dir", default="artifacts")

    args = parser.parse_args()
    if args.command == "manifest":
        return command_manifest(args)
    if args.command == "contracts":
        return command_contracts(args)
    if args.command == "parity":
        return command_parity(args)
    if args.command == "readiness":
        return command_readiness(args)
    if args.command == "compare":
        return command_compare(args)
    return command_validate_bundle(args)


if __name__ == "__main__":
    raise SystemExit(main())
