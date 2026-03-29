from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPLAY_STATUSES = {"replay_match", "replay_drifted", "replay_blocked", "replay_not_requested"}
RECOVERY_STATES = {
    "incomplete_artifact_bundle",
    "failed_node_after_partial_output",
    "resumable_after_interruption",
    "unrecoverable_partial_state",
    "completed_without_interruption",
}
RELEASE_STATUSES = {
    "release_ready",
    "release_ready_with_warnings",
    "release_candidate_only",
    "not_release_ready",
}
RELEASE_CANDIDATE_STATUSES = {
    "world_class_release_candidate",
    "strong_release_candidate_with_warnings",
    "not_yet_release_candidate",
}


@dataclass
class ArtifactDigest:
    artifact_name: str
    path: str
    schema_version: str | None
    created_at_utc: str
    size_bytes: int | None
    sha256: str | None
    required: bool
    lineage: dict[str, Any]
    exists: bool


VOLATILE_KEYS = {
    "generated_at_utc",
    "created_at_utc",
    "timestamp_utc",
    "archive_id",
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_stat(path: Path) -> tuple[int | None, str | None, str | None]:
    if not path.exists() or not path.is_file():
        return None, None, None
    data = path.read_bytes()
    created = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat()
    return len(data), hashlib.sha256(data).hexdigest(), created


def _strip_volatile(payload: Any) -> Any:
    if isinstance(payload, dict):
        return {k: _strip_volatile(v) for k, v in payload.items() if k not in VOLATILE_KEYS}
    if isinstance(payload, list):
        return [_strip_volatile(v) for v in payload]
    return payload


def stable_payload_digest(payload: dict[str, Any]) -> str:
    normalized = _strip_volatile(payload)
    encoded = json.dumps(normalized, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def build_schema_version_registry(
    *,
    run_id: str,
    artifact_schema_version: str,
    artifact_versions: dict[str, str],
    required_artifacts: list[str],
    optional_artifacts: list[str],
) -> dict[str, Any]:
    return {
        "run_id": run_id,
        "artifact_schema_version": artifact_schema_version,
        "generated_at_utc": utc_now(),
        "required_artifacts": required_artifacts,
        "optional_artifacts": optional_artifacts,
        "registry": [
            {
                "artifact_name": name,
                "schema_version": artifact_versions.get(name),
                "required": name in set(required_artifacts),
            }
            for name in sorted(set(required_artifacts + optional_artifacts))
        ],
    }


def build_recovery_report(
    *,
    run_id: str,
    artifact_schema_version: str,
    node_progress: list[str],
    resumability_report: dict[str, Any],
    run_summary: dict[str, Any],
    failed_nodes: list[str] | None = None,
) -> dict[str, Any]:
    failed_nodes = failed_nodes or []
    missing_paths = [name for name, path in (run_summary.get("artifact_paths") or {}).items() if not Path(path).exists()]
    failure_modes: list[str] = []
    recoverable = []
    resumed = list(resumability_report.get("resumed_stages", []))
    regenerated = [n for n in node_progress if n not in resumed]

    if missing_paths:
        failure_modes.append("incomplete_artifact_bundle")
    if failed_nodes:
        failure_modes.append("failed_node_after_partial_output")
    if resumability_report.get("resumable"):
        failure_modes.append("resumable_after_interruption")
        recoverable = list(resumability_report.get("reused_artifacts", []))
    if not failure_modes:
        failure_modes.append("completed_without_interruption")
    if missing_paths and not resumability_report.get("resumable"):
        failure_modes.append("unrecoverable_partial_state")

    return {
        "run_id": run_id,
        "artifact_schema_version": artifact_schema_version,
        "generated_at_utc": utc_now(),
        "failure_modes": failure_modes,
        "failed_nodes": failed_nodes,
        "recoverable_components": recoverable,
        "resumed_components": resumed,
        "regenerated_components": regenerated,
        "missing_artifacts": missing_paths,
        "recovery_summary": {
            "what_failed": failed_nodes or missing_paths,
            "what_was_recoverable": recoverable,
            "what_was_resumed": resumed,
            "what_was_regenerated": regenerated,
        },
    }


def build_performance_budget_report(
    *,
    run_id: str,
    artifact_schema_version: str,
    node_progress: list[str],
    adaptive_reasoning_summary: dict[str, Any],
    evidence_count: int,
    artifact_paths: dict[str, str],
    replay_time_ms: int | None = None,
    validation_time_ms: int | None = None,
    budget_limits: dict[str, int] | None = None,
) -> dict[str, Any]:
    budget_limits = budget_limits or {
        "max_nodes": 14,
        "max_rounds": 6,
        "max_evidence": 128,
        "max_artifacts": 96,
        "max_bundle_size_bytes": 12_000_000,
    }
    artifact_count = len(artifact_paths)
    bundle_size = 0
    for path in artifact_paths.values():
        p = Path(path)
        if p.exists() and p.is_file():
            bundle_size += p.stat().st_size

    rounds_run = int(adaptive_reasoning_summary.get("rounds_run", 0) or 0)
    flags = {
        "node_count_exceeded": len(node_progress) > budget_limits["max_nodes"],
        "rounds_exceeded": rounds_run > budget_limits["max_rounds"],
        "evidence_exceeded": evidence_count > budget_limits["max_evidence"],
        "artifact_count_exceeded": artifact_count > budget_limits["max_artifacts"],
        "bundle_size_exceeded": bundle_size > budget_limits["max_bundle_size_bytes"],
    }

    return {
        "run_id": run_id,
        "artifact_schema_version": artifact_schema_version,
        "generated_at_utc": utc_now(),
        "node_count": len(node_progress),
        "rounds_run": rounds_run,
        "evidence_count": evidence_count,
        "artifact_count": artifact_count,
        "artifact_bundle_size_bytes": bundle_size,
        "replay_time_ms": replay_time_ms,
        "validation_time_ms": validation_time_ms,
        "budget_limits": budget_limits,
        "budget_flags": flags,
    }


def build_release_readiness_report(
    *,
    run_id: str,
    artifact_schema_version: str,
    integrity_ok: bool,
    benchmark_health: str,
    operator_state: str,
    replay_status: str,
    recovery_report: dict[str, Any],
    schema_registry_ok: bool,
    unresolved_blockers: list[str],
) -> dict[str, Any]:
    warnings: list[str] = []
    blockers = list(unresolved_blockers)

    if not integrity_ok:
        blockers.append("artifact_integrity_failed")
    if benchmark_health not in {"healthy", "degraded"}:
        blockers.append("benchmark_health_insufficient")
    if operator_state in {"blocked", "review_required"}:
        warnings.append(f"operator_state:{operator_state}")
    if replay_status == "replay_blocked":
        blockers.append("replay_blocked")
    if "unrecoverable_partial_state" in recovery_report.get("failure_modes", []):
        blockers.append("unrecoverable_partial_state")
    if not schema_registry_ok:
        blockers.append("schema_registry_invalid")

    if blockers:
        status = "not_release_ready"
    elif warnings:
        status = "release_ready_with_warnings"
    elif benchmark_health == "degraded" or replay_status == "replay_drifted":
        status = "release_candidate_only"
    else:
        status = "release_ready"

    return {
        "run_id": run_id,
        "artifact_schema_version": artifact_schema_version,
        "generated_at_utc": utc_now(),
        "release_status": status,
        "integrity_ok": integrity_ok,
        "benchmark_health": benchmark_health,
        "operator_state": operator_state,
        "replay_status": replay_status,
        "recovery_behavior": recovery_report.get("failure_modes", []),
        "schema_version_coherent": schema_registry_ok,
        "unresolved_blockers": sorted(set(blockers)),
        "warnings": sorted(set(warnings)),
    }


def build_canonical_field_map(
    *,
    run_id: str,
    artifact_schema_version: str,
) -> dict[str, Any]:
    field_rows = [
        {
            "concept": "confidence",
            "canonical_field": "final_result.epistemic_scorecard.final_confidence",
            "aliases": [
                "final_result.confidence",
                "adversarial_score_summary.post_adversarial_confidence",
                "trust_signal_summary.confidence",
            ],
        },
        {
            "concept": "status_ladder",
            "canonical_field": "claim_status_protocol.allowed_statuses",
            "aliases": [
                "experiment_registry.claim_status_ladder",
                "review_packet.review_status",
            ],
        },
        {
            "concept": "lifecycle_state",
            "canonical_field": "lifecycle_transition_log.current_state",
            "aliases": ["run_registry.runs[].lifecycle_state", "release_readiness_report.operator_state"],
        },
        {
            "concept": "priority_queue",
            "canonical_field": "top_priority_action_queue.queue",
            "aliases": ["experiment_queue.queue", "research_agenda.top_priority_action_queue"],
        },
        {
            "concept": "release_report_linkage",
            "canonical_field": "release_candidate_report.justification_links",
            "aliases": ["release_readiness_report", "promotion_decision_report", "operator_workflow_summary"],
        },
    ]
    return {
        "run_id": run_id,
        "artifact_schema_version": artifact_schema_version,
        "generated_at_utc": utc_now(),
        "version": "canonical-map-v1",
        "field_mappings": field_rows,
    }


def build_operator_workflow_summary(
    *,
    run_id: str,
    artifact_schema_version: str,
    lifecycle_transition_log: dict[str, Any],
    review_packet: dict[str, Any],
    promotion_execution_report: dict[str, Any],
    replay_report: dict[str, Any],
    release_readiness_report: dict[str, Any],
) -> dict[str, Any]:
    current_state = lifecycle_transition_log.get("current_state", "unknown")
    release_status = release_readiness_report.get("release_status")
    validate_completed = bool(release_readiness_report)
    ready_for_review = review_packet.get("review_status") in {"approved", "queued"}
    ready_for_promotion = promotion_execution_report.get("execution_status") in {"promoted", "promoted_fallback_only"}
    replay_ready = replay_report.get("replay_status") in {"replay_match", "replay_drifted"}
    return {
        "run_id": run_id,
        "artifact_schema_version": artifact_schema_version,
        "generated_at_utc": utc_now(),
        "workflow_steps": [
            {"step": "run", "status": "completed" if current_state != "unknown" else "missing"},
            {"step": "validate", "status": "completed" if validate_completed else "missing"},
            {"step": "review", "status": "completed" if ready_for_review else "pending"},
            {"step": "promote", "status": "completed" if ready_for_promotion else "pending"},
            {"step": "replay", "status": "completed" if replay_ready else "pending"},
            {"step": "release-status", "status": "completed" if release_status in RELEASE_STATUSES else "missing"},
        ],
        "workflow_health": "ready" if release_status != "not_release_ready" else "blocked",
        "current_lifecycle_state": current_state,
    }


def build_compatibility_check_report(
    *,
    run_id: str,
    artifact_schema_version: str,
    artifacts: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []
    required = {
        "final_result",
        "run_summary",
        "release_readiness_report",
        "replay_report",
        "lifecycle_transition_log",
    }
    for name in sorted(required):
        checks.append(
            {
                "check": f"required_artifact:{name}",
                "status": "pass" if isinstance(artifacts.get(name), dict) else "fail",
                "reason": None if isinstance(artifacts.get(name), dict) else "missing artifact",
            }
        )
    release_status = (artifacts.get("release_readiness_report") or {}).get("release_status")
    checks.append(
        {
            "check": "release_status_supported",
            "status": "pass" if release_status in RELEASE_STATUSES else "fail",
            "reason": None if release_status in RELEASE_STATUSES else f"unsupported release_status:{release_status}",
        }
    )
    result = "compatible" if all(row["status"] == "pass" for row in checks) else "incompatible"
    return {
        "run_id": run_id,
        "artifact_schema_version": artifact_schema_version,
        "generated_at_utc": utc_now(),
        "compatibility_result": result,
        "checks": checks,
    }


def build_release_candidate_report(
    *,
    run_id: str,
    artifact_schema_version: str,
    release_readiness_report: dict[str, Any],
    compatibility_check_report: dict[str, Any],
    operator_workflow_summary: dict[str, Any],
    benchmark_results: dict[str, Any],
    adversarial_score_summary: dict[str, Any],
    replay_report: dict[str, Any],
    canonical_field_map: dict[str, Any],
) -> dict[str, Any]:
    warnings: list[str] = []
    blockers: list[str] = []
    benchmark_pass_rate = float(benchmark_results.get("pass_rate", 0.0) or 0.0)
    confidence_penalty = float(adversarial_score_summary.get("confidence_penalty", 1.0) or 1.0)
    if compatibility_check_report.get("compatibility_result") != "compatible":
        blockers.append("compatibility_check_failed")
    if release_readiness_report.get("release_status") == "not_release_ready":
        blockers.append("release_readiness_blocked")
    if replay_report.get("replay_status") == "replay_blocked":
        warnings.append("replay_not_executed")
    if benchmark_pass_rate < 0.7:
        warnings.append("benchmark_pass_rate_below_target")
    if confidence_penalty > 0.35:
        warnings.append("adversarial_confidence_penalty_high")

    if blockers:
        status = "not_yet_release_candidate"
    elif warnings:
        status = "strong_release_candidate_with_warnings"
    else:
        status = "world_class_release_candidate"

    return {
        "run_id": run_id,
        "artifact_schema_version": artifact_schema_version,
        "generated_at_utc": utc_now(),
        "release_candidate_status": status,
        "dimensions": {
            "architecture_completeness": "complete" if canonical_field_map.get("field_mappings") else "incomplete",
            "artifact_integrity": "pass" if release_readiness_report.get("integrity_ok") else "fail",
            "benchmark_promotion_health": "healthy" if benchmark_pass_rate >= 0.7 else "degraded",
            "adversarial_discipline": "pass" if confidence_penalty <= 0.35 else "warning",
            "replay_recovery_status": replay_report.get("replay_status", "unknown"),
            "operator_workflow_readiness": operator_workflow_summary.get("workflow_health", "unknown"),
        },
        "warnings": sorted(set(warnings)),
        "blockers": sorted(set(blockers)),
        "justification_links": {
            "release_readiness_report": "release_readiness_report.json",
            "compatibility_check_report": "compatibility_check_report.json",
            "operator_workflow_summary": "operator_workflow_summary.json",
            "canonical_field_map": "canonical_field_map.json",
        },
    }


def build_artifact_bundle_manifest(
    *,
    run_id: str,
    artifact_schema_version: str,
    artifact_paths: dict[str, str],
    schema_registry: dict[str, Any],
    lineage: dict[str, Any],
) -> dict[str, Any]:
    required = {row["artifact_name"] for row in schema_registry.get("registry", []) if row.get("required")}
    rows: list[dict[str, Any]] = []
    for name, path in sorted(artifact_paths.items()):
        p = Path(path)
        size, digest, created = _safe_stat(p)
        schema_version = next(
            (r.get("schema_version") for r in schema_registry.get("registry", []) if r.get("artifact_name") == name),
            None,
        )
        rows.append(
            ArtifactDigest(
                artifact_name=name,
                path=path,
                schema_version=schema_version,
                created_at_utc=created or utc_now(),
                size_bytes=size,
                sha256=digest,
                required=name in required,
                lineage={"run_id": run_id, **lineage},
                exists=p.exists(),
            ).__dict__
        )
    return {
        "run_id": run_id,
        "artifact_schema_version": artifact_schema_version,
        "generated_at_utc": utc_now(),
        "artifacts": rows,
        "required_count": len(required),
        "tracked_count": len(rows),
    }


def evaluate_manifest_integrity(manifest: dict[str, Any]) -> dict[str, Any]:
    missing_required: list[str] = []
    checksum_mismatch: list[str] = []
    for row in manifest.get("artifacts", []):
        if not isinstance(row, dict):
            continue
        path = Path(row.get("path", ""))
        required = bool(row.get("required"))
        if required and (not path.exists()):
            missing_required.append(row.get("artifact_name", "unknown"))
            continue
        if path.exists() and path.is_file() and row.get("sha256"):
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest != row.get("sha256"):
                checksum_mismatch.append(row.get("artifact_name", "unknown"))
    return {
        "ok": not missing_required and not checksum_mismatch,
        "missing_required_artifacts": sorted(set(missing_required)),
        "checksum_mismatch_artifacts": sorted(set(checksum_mismatch)),
    }


def build_replay_report(
    *,
    source_run_id: str,
    replay_run_id: str,
    compared_artifacts: list[str],
    source_artifacts: dict[str, dict[str, Any]],
    replay_artifacts: dict[str, dict[str, Any]],
    blocked_reason: str | None = None,
) -> dict[str, Any]:
    started = time.perf_counter()
    if blocked_reason:
        return {
            "source_run_id": source_run_id,
            "replay_run_id": replay_run_id,
            "generated_at_utc": utc_now(),
            "replay_status": "replay_blocked",
            "matched_artifacts": [],
            "drifted_artifacts": compared_artifacts,
            "replay_rationale": blocked_reason,
            "replay_time_ms": int((time.perf_counter() - started) * 1000),
        }

    matched: list[str] = []
    drifted: list[str] = []
    for name in compared_artifacts:
        if stable_payload_digest(source_artifacts.get(name, {})) == stable_payload_digest(replay_artifacts.get(name, {})):
            matched.append(name)
        else:
            drifted.append(name)
    status = "replay_match" if not drifted else "replay_drifted"
    rationale = "all compared artifacts matched" if not drifted else "normalized payload digests differ"
    return {
        "source_run_id": source_run_id,
        "replay_run_id": replay_run_id,
        "generated_at_utc": utc_now(),
        "replay_status": status,
        "matched_artifacts": matched,
        "drifted_artifacts": drifted,
        "replay_rationale": rationale,
        "replay_time_ms": int((time.perf_counter() - started) * 1000),
    }
