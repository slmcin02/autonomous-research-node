from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

LIFECYCLE_STATES = {
    "created",
    "running",
    "paused",
    "resumable",
    "completed",
    "review_required",
    "promotable",
    "promoted",
    "blocked",
    "archived",
}

REVIEW_OUTCOMES = {
    "approve_for_promotion",
    "approve_fallback_only",
    "require_more_evidence",
    "keep_blocked",
}


PROMOTION_EXECUTION_STATUSES = {
    "not_executed",
    "promoted",
    "promoted_fallback_only",
    "promoted_after_review_approval",
    "blocked",
}


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def transition(from_state: str, to_state: str, reason: str, *, at_utc: str | None = None) -> dict[str, Any]:
    if from_state not in LIFECYCLE_STATES or to_state not in LIFECYCLE_STATES:
        raise ValueError("invalid lifecycle transition state")
    return {
        "from_state": from_state,
        "to_state": to_state,
        "reason": reason,
        "timestamp_utc": at_utc or now_utc(),
    }


def build_resumability_report(
    *,
    run_id: str,
    artifact_schema_version: str,
    continuation_source_run_id: str | None,
    resumed_stages: list[str],
    skipped_stages: list[str],
    reused_artifacts: list[str],
    continuation_rationale: str | None,
) -> dict[str, Any]:
    # A parent ID alone does not establish that any artifact was recovered.
    resumable = bool(reused_artifacts)
    return {
        "run_id": run_id,
        "artifact_schema_version": artifact_schema_version,
        "resumable": resumable,
        "resumability_status": "resumable" if resumable else "fresh_run",
        "continuation_source_run_id": continuation_source_run_id,
        "resumed_stages": resumed_stages,
        "skipped_stages": skipped_stages,
        "reused_artifacts": reused_artifacts,
        "continuation_rationale": continuation_rationale or "",
        "deterministic_reuse_rule": "reuse by explicit source run and artifact-name allowlist",
    }


def build_review_packet(
    *,
    run_id: str,
    artifact_schema_version: str,
    promotion_decision_report: dict[str, Any],
    acceptance_gate_results: dict[str, Any],
    adversarial_critic_report: dict[str, Any],
    alternate_explanations: dict[str, Any],
    adversarial_score_summary: dict[str, Any],
    experiment_queue: list[dict[str, Any]],
) -> dict[str, Any]:
    failed_gates = list(acceptance_gate_results.get("failed_gate_ids", []))
    unresolved_objections = [
        row
        for row in adversarial_critic_report.get("objections", [])
        if isinstance(row, dict) and row.get("status") not in {"resolved", "mitigated"}
    ]
    viable_alternates = [
        row
        for row in alternate_explanations.get("alternates", [])
        if isinstance(row, dict) and row.get("status") in {"viable", "plausible"}
    ]
    review_required = bool(
        failed_gates
        or unresolved_objections
        or promotion_decision_report.get("decision") in {"blocked", "review_required"}
    )
    promotion_blockers = []
    if promotion_decision_report.get("decision") == "blocked":
        promotion_blockers.append("promotion_decision_blocked")
    promotion_blockers.extend(f"failed_gate:{gate}" for gate in failed_gates)

    return {
        "run_id": run_id,
        "artifact_schema_version": artifact_schema_version,
        "review_required": review_required,
        "review_status": "queued" if review_required else "not_required",
        "failed_gates": failed_gates,
        "unresolved_adversarial_objections": unresolved_objections,
        "promotion_blockers": promotion_blockers,
        "open_experiment_items": experiment_queue[:10],
        "confidence_penalties": {
            "confidence_penalty": adversarial_score_summary.get("confidence_penalty", 0.0),
            "post_adversarial_confidence": adversarial_score_summary.get("post_adversarial_confidence", 0.0),
        },
        "strongest_viable_alternate_explanations": viable_alternates[:5],
        "allowed_review_outcomes": sorted(REVIEW_OUTCOMES),
        "suggested_review_outcome": (
            "keep_blocked"
            if promotion_decision_report.get("decision") == "blocked"
            else ("require_more_evidence" if review_required else "approve_for_promotion")
        ),
    }


def build_promotion_execution_report(
    *,
    run_id: str,
    artifact_schema_version: str,
    promotion_decision_report: dict[str, Any],
    review_packet: dict[str, Any],
    review_outcome: str | None,
) -> dict[str, Any]:
    decision = promotion_decision_report.get("decision", "blocked")
    executed = False
    status = "not_executed"
    rationale = "promotion not executed"
    constraints: list[str] = []

    if decision == "blocked":
        status = "blocked"
        rationale = "promotion decision is blocked"
    elif decision == "fallback_only_promotable":
        if review_outcome == "approve_fallback_only" or not review_packet.get("review_required"):
            executed = True
            status = "promoted_fallback_only"
            constraints = ["fallback_only"]
            rationale = "fallback-only promotable decision executed"
    elif decision == "promotable":
        if review_outcome == "approve_for_promotion":
            executed = True
            status = "promoted_after_review_approval"
            rationale = "promotable decision executed after review approval"
        elif not review_packet.get("review_required"):
            executed = True
            status = "promoted"
            rationale = "promotable decision executed without blocking review"
    elif decision == "review_required":
        rationale = "awaiting review outcome"

    return {
        "run_id": run_id,
        "artifact_schema_version": artifact_schema_version,
        "promotion_decision": decision,
        "review_outcome": review_outcome,
        "executed": executed,
        "execution_status": status,
        "constraints": constraints,
        "rationale": rationale,
        "evidence": {
            "promotion_decision_report_status": promotion_decision_report.get("status"),
            "review_required": bool(review_packet.get("review_required")),
            "failed_gates": list(review_packet.get("failed_gates", [])),
            "promotion_blockers": list(review_packet.get("promotion_blockers", [])),
        },
    }


def lifecycle_from_reports(
    *,
    run_id: str,
    artifact_schema_version: str,
    promotion_execution_report: dict[str, Any],
    review_packet: dict[str, Any],
    resumability_report: dict[str, Any],
    mode_label: str,
) -> tuple[dict[str, Any], str]:
    transitions = [
        transition("created", "running", "orchestrator execution started"),
        transition("running", "completed", "all orchestrator nodes completed"),
    ]
    final_state = "completed"

    if review_packet.get("review_required"):
        transitions.append(transition(final_state, "review_required", "review packet queued with blockers or failed gates"))
        final_state = "review_required"

    decision = promotion_execution_report.get("promotion_decision")
    exec_status = promotion_execution_report.get("execution_status")
    if decision in {"promotable", "fallback_only_promotable"}:
        transitions.append(transition(final_state, "promotable", f"decision={decision}"))
        final_state = "promotable"
    elif decision == "blocked":
        transitions.append(transition(final_state, "blocked", "promotion decision blocked"))
        final_state = "blocked"

    if exec_status in {"promoted", "promoted_fallback_only", "promoted_after_review_approval"}:
        transitions.append(transition(final_state, "promoted", f"execution_status={exec_status}"))
        final_state = "promoted"

    if resumability_report.get("resumable"):
        transitions.append(transition(final_state, "resumable", "continuation metadata and reusable artifacts available"))
        final_state = "resumable"

    transitions.append(transition(final_state, "archived", "artifacts persisted to local registry"))
    final_state = "archived"

    return {
        "run_id": run_id,
        "artifact_schema_version": artifact_schema_version,
        "mode_label": mode_label,
        "states": sorted(LIFECYCLE_STATES),
        "transitions": transitions,
        "current_state": final_state,
    }, final_state


def _load_json(path: Path, default: dict[str, Any]) -> dict[str, Any]:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def update_run_registry(
    *,
    artifacts_dir: str,
    run_row: dict[str, Any],
) -> dict[str, Any]:
    registry_path = Path(artifacts_dir) / "run_registry.json"
    payload = _load_json(
        registry_path,
        {
            "schema": "operator-run-registry-v1",
            "generated_at_utc": now_utc(),
            "runs": [],
        },
    )
    runs = [row for row in payload.get("runs", []) if row.get("run_id") != run_row.get("run_id")]
    runs.append(run_row)
    runs.sort(key=lambda row: str(row.get("run_id")))
    payload["generated_at_utc"] = now_utc()
    payload["runs"] = runs
    registry_path.parent.mkdir(parents=True, exist_ok=True)
    registry_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def build_operator_summary(registry_payload: dict[str, Any]) -> dict[str, Any]:
    runs = list(registry_payload.get("runs", []))

    def _rows(predicate: Any) -> list[dict[str, Any]]:
        return [
            {
                "run_id": row.get("run_id"),
                "project_id": row.get("project_id"),
                "state": row.get("lifecycle_state"),
                "reason": row.get("lifecycle_reason"),
                "constraint": row.get("promotion_constraint"),
            }
            for row in runs
            if predicate(row)
        ]

    return {
        "schema": "operator-summary-v1",
        "generated_at_utc": now_utc(),
        "total_runs": len(runs),
        "active_runs": _rows(lambda row: row.get("lifecycle_state") in {"created", "running", "paused"}),
        "resumable_runs": _rows(lambda row: row.get("resumability_status") == "resumable"),
        "awaiting_review": _rows(lambda row: row.get("review_status") == "queued"),
        "promotable_runs": _rows(lambda row: row.get("promotion_decision") in {"promotable", "fallback_only_promotable"}),
        "blocked_runs": _rows(lambda row: row.get("lifecycle_state") == "blocked" or row.get("promotion_decision") == "blocked"),
        "promoted_runs": _rows(lambda row: str(row.get("promotion_execution_status", "")).startswith("promoted")),
    }
