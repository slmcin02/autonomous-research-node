from __future__ import annotations

import difflib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "2026-03-research-quality-v1"
EXPECTED_ARTIFACTS = ("evidence_package", "synthesis", "critique", "final_result", "run_summary")


@dataclass
class ValidationErrorDetail:
    artifact: str
    message: str


def artifact_versions() -> dict[str, str]:
    return {name: SCHEMA_VERSION for name in EXPECTED_ARTIFACTS}


def build_run_metadata(
    *,
    run_id: str,
    query: str,
    project_id: str | None,
    mode_summary: dict[str, Any],
    config_snapshot: dict[str, Any],
) -> dict[str, Any]:
    return {
        "run_id": run_id,
        "query_snapshot": {"query": query, "project_id": project_id},
        "mode_summary": mode_summary,
        "config_snapshot": config_snapshot,
        "artifact_schema_version": SCHEMA_VERSION,
    }


def validate_evidence_package(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    evidence = payload.get("evidence")
    if not isinstance(evidence, list) or not evidence:
        errors.append("evidence must be a non-empty list")
        return errors
    for idx, item in enumerate(evidence):
        if not item.get("evidence_id"):
            errors.append(f"evidence[{idx}] missing evidence_id")
        if not item.get("source"):
            errors.append(f"evidence[{idx}] missing source")
        if not item.get("snippet"):
            errors.append(f"evidence[{idx}] missing snippet")
        if not item.get("inclusion_reason"):
            errors.append(f"evidence[{idx}] missing inclusion_reason")
    return errors


def validate_synthesis(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    findings = payload.get("findings")
    if not isinstance(findings, list) or not findings:
        errors.append("findings must be a non-empty list")
    for idx, finding in enumerate(findings or []):
        if not finding.get("claim"):
            errors.append(f"findings[{idx}] missing claim")
        if not finding.get("evidence_ids"):
            errors.append(f"findings[{idx}] missing evidence_ids")
    return errors


def validate_critique(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    required_lists = ("weaknesses", "uncertainty_flags", "missing_evidence")
    for field in required_lists:
        if not isinstance(payload.get(field), list):
            errors.append(f"{field} must be a list")
    return errors


def validate_final_result(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    if not isinstance(payload.get("claims"), list):
        errors.append("claims must be a list")
    if "run_metadata" not in payload:
        errors.append("missing run_metadata")
    return errors


def validate_run_summary(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    artifact_paths = payload.get("artifact_paths", {})
    missing = [name for name in EXPECTED_ARTIFACTS if name not in artifact_paths]
    if missing:
        errors.append(f"missing artifact paths: {', '.join(missing)}")
    if "run_metadata" not in payload:
        errors.append("missing run_metadata")
    return errors


def validate_all_artifacts(artifacts: dict[str, dict[str, Any]]) -> list[ValidationErrorDetail]:
    validators = {
        "evidence_package": validate_evidence_package,
        "synthesis": validate_synthesis,
        "critique": validate_critique,
        "final_result": validate_final_result,
        "run_summary": validate_run_summary,
    }
    errors: list[ValidationErrorDetail] = []
    for name, validator in validators.items():
        payload = artifacts.get(name)
        if not isinstance(payload, dict):
            errors.append(ValidationErrorDetail(artifact=name, message="artifact payload missing or invalid"))
            continue
        for message in validator(payload):
            errors.append(ValidationErrorDetail(artifact=name, message=message))
    return errors


def validate_or_raise(artifacts: dict[str, dict[str, Any]]) -> None:
    errors = validate_all_artifacts(artifacts)
    if not errors:
        return
    detail = "; ".join(f"{e.artifact}: {e.message}" for e in errors)
    raise ValueError(f"Malformed run artifacts: {detail}")


def load_run_artifacts(artifacts_dir: str, run_id: str) -> dict[str, dict[str, Any]]:
    run_dir = Path(artifacts_dir) / "runs" / run_id
    artifacts: dict[str, dict[str, Any]] = {}
    for name in EXPECTED_ARTIFACTS:
        file = run_dir / f"{name}.json"
        if file.exists():
            artifacts[name] = json.loads(file.read_text(encoding="utf-8"))
    return artifacts


def compare_runs_payload(left: dict[str, dict[str, Any]], right: dict[str, dict[str, Any]]) -> dict[str, Any]:
    report: dict[str, Any] = {"changed_artifacts": [], "artifact_diffs": {}}
    for artifact in EXPECTED_ARTIFACTS:
        left_payload = left.get(artifact, {})
        right_payload = right.get(artifact, {})
        if left_payload == right_payload:
            continue
        left_text = json.dumps(left_payload, indent=2, sort_keys=True).splitlines()
        right_text = json.dumps(right_payload, indent=2, sort_keys=True).splitlines()
        report["changed_artifacts"].append(artifact)
        report["artifact_diffs"][artifact] = list(
            difflib.unified_diff(left_text, right_text, fromfile=f"{artifact}:left", tofile=f"{artifact}:right", lineterm="")
        )[:120]
    report["is_identical"] = not report["changed_artifacts"]
    return report
