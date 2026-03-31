from __future__ import annotations

import difflib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from typing import Any

from services.eval.benchmark_governance import (
    validate_acceptance_gate_results,
    validate_benchmark_corpus_manifest,
    validate_benchmark_results,
    validate_promotion_decision_report,
    validate_trust_signal_summary,
)

SCHEMA_VERSION = "2026-03-research-quality-v3-epistemic"
EXPECTED_ARTIFACTS = (
    "hypotheses",
    "evidence_package",
    "synthesis",
    "critique",
    "evidence_gap_records",
    "followup_retrieval_results",
    "challenger_retrieval_results",
    "readjudication_deltas",
    "cross_run_memory_snapshot",
    "reused_prior_run_items",
    "carryover_unresolved_items",
    "cross_run_delta_summary",
    "research_agenda",
    "agenda_items",
    "agenda_priority_scores",
    "program_summary",
    "persistent_carryover_items",
    "top_priority_action_queue",
    "experiment_registry",
    "experiment_items",
    "claim_status_protocol",
    "upgrade_downgrade_rules",
    "experiment_queue",
    "experiment_program_summary",
    "confidence_assessment_report",
    "cross_domain_synthesis_report",
    "research_continuation_decision",
    "mode_capability_manifest",
    "adapter_contract_results",
    "structural_parity_report",
    "mode_quality_delta_report",
    "real_mode_readiness_report",
    "benchmark_corpus_manifest",
    "benchmark_results",
    "acceptance_gate_results",
    "promotion_decision_report",
    "trust_signal_summary",
    "adversarial_critic_report",
    "alternate_explanations",
    "anti_self_confirmation_report",
    "adversarial_score_summary",
    "winner_survival_report",
    "run_registry",
    "lifecycle_transition_log",
    "resumability_report",
    "review_queue",
    "review_packet",
    "promotion_execution_report",
    "operator_summary",
    "final_result",
    "run_summary",
    "replay_report",
    "recovery_report",
    "artifact_bundle_manifest",
    "schema_version_registry",
    "performance_budget_report",
    "release_readiness_report",
    "canonical_field_map",
    "compatibility_check_report",
    "operator_workflow_summary",
    "release_candidate_report",
)
VERDICTS = {"supported", "mixed", "unresolved", "unsupported"}
HARDENING_ARTIFACTS = {
    "replay_report",
    "recovery_report",
    "artifact_bundle_manifest",
    "schema_version_registry",
    "performance_budget_report",
    "release_readiness_report",
    "canonical_field_map",
    "compatibility_check_report",
    "operator_workflow_summary",
    "release_candidate_report",
}

AGENDA_ACTIONS = {
    "retrieve_more_support",
    "run_challenger_query",
    "resolve_low_coverage",
    "disambiguate_mechanism",
    "revisit_rejected_hypothesis",
    "rerun_with_prior_memory",
    "defer_insufficient_signal",
    "mark_persistently_unresolved",
}

CLAIM_STATUS_LADDER = [
    "tentative",
    "weakly_supported",
    "supported",
    "strongly_supported",
    "mixed",
    "unresolved",
    "weakened",
    "unsupported",
]
CONFIDENCE_LADDER = [
    "proven",
    "strongly_supported",
    "moderately_supported",
    "weakly_supported",
    "speculative",
    "contradicted",
    "insufficient_evidence",
]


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
    normalized_query = query.strip()
    query_fingerprint = sha256(normalized_query.encode("utf-8")).hexdigest()
    config_fingerprint = sha256(json.dumps(config_snapshot, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
    return {
        "run_id": run_id,
        "query_snapshot": {"query": query, "project_id": project_id, "query_fingerprint": query_fingerprint},
        "mode_summary": mode_summary,
        "config_snapshot": config_snapshot,
        "config_fingerprint": config_fingerprint,
        "run_fingerprint": sha256(f"{query_fingerprint}:{config_fingerprint}".encode("utf-8")).hexdigest(),
        "artifact_schema_version": SCHEMA_VERSION,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
    }


def validate_evidence_package(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    evidence = payload.get("evidence")
    if not isinstance(evidence, list) or not evidence:
        errors.append("evidence must be a non-empty list")
        return errors
    if not isinstance(payload.get("retrieval_mode"), str):
        errors.append("retrieval_mode must be a string")
    if not isinstance(payload.get("retrieval_components"), dict):
        errors.append("retrieval_components must be a dict")
    if not isinstance(payload.get("per_hypothesis_evidence"), list):
        errors.append("per_hypothesis_evidence must be a list")
    for idx, item in enumerate(evidence):
        if not item.get("evidence_id"):
            errors.append(f"evidence[{idx}] missing evidence_id")
        if not isinstance(item.get("rank"), int):
            errors.append(f"evidence[{idx}] missing or invalid rank")
        if not item.get("source"):
            errors.append(f"evidence[{idx}] missing source")
        source = item.get("source", {})
        if not source.get("source_id"):
            errors.append(f"evidence[{idx}] missing source.source_id")
        if not source.get("source_type"):
            errors.append(f"evidence[{idx}] missing source.source_type")
        if not item.get("snippet"):
            errors.append(f"evidence[{idx}] missing snippet")
        if not item.get("inclusion_reason"):
            errors.append(f"evidence[{idx}] missing inclusion_reason")
        ranking = item.get("ranking")
        if not isinstance(ranking, dict):
            errors.append(f"evidence[{idx}] ranking must be a dict")
        elif "score" not in ranking:
            errors.append(f"evidence[{idx}] ranking missing score")
    return errors


def _validate_claim_ledger_entry(entry: dict[str, Any], idx: int, *, prefix: str = "claim_ledger") -> list[str]:
    errors: list[str] = []
    required = {
        "claim_id",
        "hypothesis_id",
        "claim_text",
        "support_evidence_ids",
        "contradicting_evidence_ids",
        "neutral_evidence_ids",
        "source_weighted_support",
        "source_weighted_contradiction",
        "evidence_balance",
        "coverage_score",
        "contradiction_severity",
        "verdict",
        "confidence_explanation",
    }
    missing = sorted(field for field in required if field not in entry)
    if missing:
        errors.append(f"{prefix}[{idx}] missing fields: {', '.join(missing)}")
        return errors
    if entry.get("verdict") not in VERDICTS:
        errors.append(f"{prefix}[{idx}] verdict must be one of {sorted(VERDICTS)}")
    for field in ("support_evidence_ids", "contradicting_evidence_ids", "neutral_evidence_ids"):
        if not isinstance(entry.get(field), list):
            errors.append(f"{prefix}[{idx}].{field} must be a list")
    return errors


def validate_hypotheses(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    hypotheses = payload.get("hypotheses")
    if not isinstance(hypotheses, list) or not hypotheses:
        errors.append("hypotheses must be a non-empty list")
        return errors
    ranking = payload.get("ranking")
    if not isinstance(ranking, list) or not ranking:
        errors.append("ranking must be a non-empty list")
    required_fields = {
        "hypothesis_id",
        "statement",
        "rationale",
        "status",
        "support_score",
        "confidence",
        "contradiction_flag",
        "coverage_gap",
        "synthesis_v1",
        "critique_v1",
        "synthesis_v2",
        "revision_notes",
        "revision_applied",
        "revision_improved_confidence",
        "revision_remaining_gaps",
        "final_support_score",
        "final_confidence",
        "final_contradiction_flag",
        "revision_quality_signals",
        "claim_ledger",
        "hypothesis_adjudication",
    }
    for idx, item in enumerate(hypotheses):
        missing = sorted(field for field in required_fields if field not in item)
        if missing:
            errors.append(f"hypotheses[{idx}] missing fields: {', '.join(missing)}")
            continue
        claim_ledger = item.get("claim_ledger")
        if not isinstance(claim_ledger, list) or not claim_ledger:
            errors.append(f"hypotheses[{idx}].claim_ledger must be a non-empty list")
        else:
            for cidx, claim in enumerate(claim_ledger):
                errors.extend(_validate_claim_ledger_entry(claim, cidx, prefix=f"hypotheses[{idx}].claim_ledger"))
        adjudication = item.get("hypothesis_adjudication")
        if not isinstance(adjudication, dict):
            errors.append(f"hypotheses[{idx}].hypothesis_adjudication must be a dict")
        elif adjudication.get("verdict") not in VERDICTS:
            errors.append(f"hypotheses[{idx}].hypothesis_adjudication.verdict must be one of {sorted(VERDICTS)}")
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
        if "confidence" not in finding:
            errors.append(f"findings[{idx}] missing confidence")
    if not isinstance(payload.get("claims"), list) or not payload.get("claims"):
        errors.append("claims must be a non-empty list")
    if not isinstance(payload.get("per_hypothesis_synthesis"), list):
        errors.append("per_hypothesis_synthesis must be a list")
    revision_stage = payload.get("revision_stage")
    if not isinstance(revision_stage, dict):
        errors.append("revision_stage must be a dict")
    elif not isinstance(revision_stage.get("per_hypothesis_revision"), list):
        errors.append("revision_stage.per_hypothesis_revision must be a list")
    else:
        for idx, row in enumerate(revision_stage.get("per_hypothesis_revision", [])):
            if not isinstance(row.get("claim_ledger"), list):
                errors.append(f"revision_stage.per_hypothesis_revision[{idx}].claim_ledger must be a list")
    if not isinstance(payload.get("revision_quality_signals"), list):
        errors.append("revision_quality_signals must be a list")
    return errors


def validate_critique(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    required_lists = ("weaknesses", "uncertainty_flags", "missing_evidence")
    for field in required_lists:
        if not isinstance(payload.get(field), list):
            errors.append(f"{field} must be a list")
    if not isinstance(payload.get("low_confidence_claims"), list):
        errors.append("low_confidence_claims must be a list")
    if not isinstance(payload.get("contradictions"), list):
        errors.append("contradictions must be a list")
    if not isinstance(payload.get("per_hypothesis_critique"), list):
        errors.append("per_hypothesis_critique must be a list")
    if not isinstance(payload.get("revision_rescoring"), list):
        errors.append("revision_rescoring must be a list")
    return errors


def validate_evidence_gap_records(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    records = payload.get("records")
    if not isinstance(records, list):
        errors.append("records must be a list")
        return errors
    required = {
        "gap_id",
        "hypothesis_id",
        "claim_id",
        "gap_type",
        "description",
        "priority",
        "suggested_followup_query",
        "suggested_challenger_query",
    }
    for idx, row in enumerate(records):
        if not isinstance(row, dict):
            errors.append(f"records[{idx}] must be an object")
            continue
        missing = sorted(field for field in required if field not in row)
        if missing:
            errors.append(f"records[{idx}] missing fields: {', '.join(missing)}")
    return errors


def _validate_targeted_retrieval(payload: dict[str, Any], *, field: str = "results") -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    results = payload.get(field)
    if not isinstance(results, list):
        errors.append(f"{field} must be a list")
        return errors
    for idx, row in enumerate(results):
        if not isinstance(row, dict):
            errors.append(f"{field}[{idx}] must be an object")
            continue
        for required in ("query_id", "stage", "gap_id", "hypothesis_id", "claim_id", "query", "evidence_refs"):
            if required not in row:
                errors.append(f"{field}[{idx}] missing {required}")
        if not isinstance(row.get("evidence_refs"), list):
            errors.append(f"{field}[{idx}].evidence_refs must be a list")
    return errors


def validate_followup_retrieval_results(payload: dict[str, Any]) -> list[str]:
    return _validate_targeted_retrieval(payload)


def validate_challenger_retrieval_results(payload: dict[str, Any]) -> list[str]:
    return _validate_targeted_retrieval(payload)


def validate_readjudication_deltas(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    deltas = payload.get("deltas")
    if not isinstance(deltas, list):
        errors.append("deltas must be a list")
        return errors
    for idx, row in enumerate(deltas):
        if not isinstance(row, dict):
            errors.append(f"deltas[{idx}] must be an object")
            continue
        for required in ("hypothesis_id", "before_adjudication", "after_adjudication", "claim_deltas"):
            if required not in row:
                errors.append(f"deltas[{idx}] missing {required}")
        if not isinstance(row.get("claim_deltas"), list):
            errors.append(f"deltas[{idx}].claim_deltas must be a list")
    return errors


def _validate_epistemic_scorecard(scorecard: dict[str, Any], *, prefix: str = "epistemic_scorecard") -> list[str]:
    errors: list[str] = []
    required = {
        "selected_hypothesis_id",
        "selected_claim_verdicts",
        "total_supported_claims",
        "total_mixed_claims",
        "total_unresolved_claims",
        "total_unsupported_claims",
        "strongest_supporting_evidence_ids",
        "strongest_contradicting_evidence_ids",
        "final_confidence_rationale",
    }
    missing = sorted(field for field in required if field not in scorecard)
    if missing:
        errors.append(f"{prefix} missing fields: {', '.join(missing)}")
        return errors
    if not isinstance(scorecard.get("selected_claim_verdicts"), list):
        errors.append(f"{prefix}.selected_claim_verdicts must be a list")
    else:
        for idx, row in enumerate(scorecard["selected_claim_verdicts"]):
            if row.get("verdict") not in VERDICTS:
                errors.append(f"{prefix}.selected_claim_verdicts[{idx}].verdict must be one of {sorted(VERDICTS)}")
    return errors


def validate_final_result(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    if not isinstance(payload.get("claims"), list):
        errors.append("claims must be a list")
    if "run_metadata" not in payload:
        errors.append("missing run_metadata")
    if not isinstance(payload.get("artifact_schema_versions"), dict):
        errors.append("artifact_schema_versions must be a dict")
    if "selected_hypothesis_id" not in payload:
        errors.append("missing selected_hypothesis_id")
    if not isinstance(payload.get("hypothesis_ranking"), list):
        errors.append("hypothesis_ranking must be a list")
    if not isinstance(payload.get("revision_quality_signals"), list):
        errors.append("revision_quality_signals must be a list")
    if not isinstance(payload.get("adaptive_reasoning_summary"), dict):
        errors.append("adaptive_reasoning_summary must be a dict")
    if not isinstance(payload.get("selected_claim_ledger"), list):
        errors.append("selected_claim_ledger must be a list")
    else:
        for idx, claim in enumerate(payload.get("selected_claim_ledger", [])):
            errors.extend(_validate_claim_ledger_entry(claim, idx, prefix="selected_claim_ledger"))
    scorecard = payload.get("epistemic_scorecard")
    if not isinstance(scorecard, dict):
        errors.append("epistemic_scorecard must be a dict")
    else:
        errors.extend(_validate_epistemic_scorecard(scorecard))
    return errors


def validate_run_summary(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    artifact_paths = payload.get("artifact_paths", {})
    if not artifact_paths:
        errors.append("artifact_paths must be non-empty")
    if "run_metadata" not in payload:
        errors.append("missing run_metadata")
    if not payload.get("generated_at_utc"):
        errors.append("missing generated_at_utc")
    if not isinstance(payload.get("epistemic_scorecard"), dict):
        errors.append("epistemic_scorecard must be a dict")
    else:
        errors.extend(_validate_epistemic_scorecard(payload["epistemic_scorecard"], prefix="run_summary.epistemic_scorecard"))
    if not isinstance(payload.get("adaptive_reasoning_summary"), dict):
        errors.append("adaptive_reasoning_summary must be a dict")
    return errors


def validate_cross_run_memory_snapshot(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    if not isinstance(payload.get("selected_hypothesis"), dict):
        errors.append("selected_hypothesis must be a dict")
    if not isinstance(payload.get("hypothesis_ranking"), list):
        errors.append("hypothesis_ranking must be a list")
    if not isinstance(payload.get("claim_ledger"), list):
        errors.append("claim_ledger must be a list")
    if not isinstance(payload.get("unresolved_claims"), list):
        errors.append("unresolved_claims must be a list")
    if not isinstance(payload.get("evidence_gaps"), list):
        errors.append("evidence_gaps must be a list")
    if not isinstance(payload.get("useful_followup_queries"), list):
        errors.append("useful_followup_queries must be a list")
    if not isinstance(payload.get("challenger_queries"), list):
        errors.append("challenger_queries must be a list")
    if not isinstance(payload.get("stop_reasons"), list):
        errors.append("stop_reasons must be a list")
    if not isinstance(payload.get("convergence_summary"), dict):
        errors.append("convergence_summary must be a dict")
    return errors


def validate_reused_prior_run_items(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    for key in (
        "source_run_ids",
        "seed_hypotheses",
        "watchlist_unresolved_claims",
        "seed_evidence_gaps",
        "proposed_followup_queries",
        "proposed_challenger_queries",
    ):
        if not isinstance(payload.get(key), list):
            errors.append(f"{key} must be a list")
    return errors


def validate_carryover_unresolved_items(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    items = payload.get("items")
    if not isinstance(items, list):
        errors.append("items must be a list")
        return errors
    valid_status = {"pending_resolution", "remained_unresolved", "partially_improved", "resolved"}
    for idx, row in enumerate(items):
        if not isinstance(row, dict):
            errors.append(f"items[{idx}] must be an object")
            continue
        if row.get("carryover_status") not in valid_status:
            errors.append(f"items[{idx}].carryover_status must be one of {sorted(valid_status)}")
        if "lineage" in row and not isinstance(row.get("lineage"), dict):
            errors.append(f"items[{idx}].lineage must be a dict when present")
    return errors


def validate_cross_run_delta_summary(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    required = (
        "source_run_ids",
        "reused_hypotheses_count",
        "reused_unresolved_claims_count",
        "reused_followup_query_count",
        "prior_vs_current_verdicts",
        "confidence_changes",
        "stop_reason_diff",
    )
    for key in required:
        if key not in payload:
            errors.append(f"missing {key}")
    if not isinstance(payload.get("source_run_ids", []), list):
        errors.append("source_run_ids must be a list")
    if not isinstance(payload.get("prior_vs_current_verdicts", {}), dict):
        errors.append("prior_vs_current_verdicts must be a dict")
    if not isinstance(payload.get("confidence_changes", []), list):
        errors.append("confidence_changes must be a list")
    return errors


def validate_research_agenda(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    if not isinstance(payload.get("source_run_ids"), list):
        errors.append("source_run_ids must be a list")
    if not isinstance(payload.get("agenda_item_ids"), list):
        errors.append("agenda_item_ids must be a list")
    if not isinstance(payload.get("top_priority_action_queue"), list):
        errors.append("top_priority_action_queue must be a list")
    return errors


def validate_agenda_items(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    items = payload.get("items")
    if not isinstance(items, list):
        errors.append("items must be a list")
        return errors
    required = {
        "agenda_item_id",
        "source_run_ids",
        "item_type",
        "description",
        "current_status",
        "priority_score",
        "urgency",
        "recurrence_count",
        "recommended_next_action",
        "rationale",
    }
    for idx, row in enumerate(items):
        if not isinstance(row, dict):
            errors.append(f"items[{idx}] must be an object")
            continue
        missing = sorted(field for field in required if field not in row)
        if missing:
            errors.append(f"items[{idx}] missing fields: {', '.join(missing)}")
        if row.get("recommended_next_action") not in AGENDA_ACTIONS:
            errors.append(f"items[{idx}].recommended_next_action must be one of {sorted(AGENDA_ACTIONS)}")
        if not isinstance(row.get("source_run_ids"), list):
            errors.append(f"items[{idx}].source_run_ids must be a list")
    return errors


def validate_agenda_priority_scores(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    scores = payload.get("scores")
    if not isinstance(scores, list):
        errors.append("scores must be a list")
        return errors
    for idx, row in enumerate(scores):
        if not isinstance(row, dict):
            errors.append(f"scores[{idx}] must be an object")
            continue
        if not row.get("agenda_item_id"):
            errors.append(f"scores[{idx}] missing agenda_item_id")
        components = row.get("score_components")
        if not isinstance(components, dict):
            errors.append(f"scores[{idx}].score_components must be a dict")
            continue
        if "final_score" not in components:
            errors.append(f"scores[{idx}].score_components missing final_score")
    return errors


def validate_program_summary(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    required_lists = (
        "what_matters_most_next",
        "likely_receive_another_run",
        "should_be_deferred",
        "unresolved_across_multiple_runs",
        "action_queue",
    )
    for field in required_lists:
        if not isinstance(payload.get(field), list):
            errors.append(f"{field} must be a list")
    return errors


def validate_persistent_carryover_items(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    if not isinstance(payload.get("items"), list):
        errors.append("items must be a list")
    return errors


def validate_top_priority_action_queue(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    queue = payload.get("queue")
    if not isinstance(queue, list):
        errors.append("queue must be a list")
        return errors
    for idx, row in enumerate(queue):
        if not isinstance(row, dict):
            errors.append(f"queue[{idx}] must be an object")
            continue
        if row.get("recommended_next_action") not in AGENDA_ACTIONS:
            errors.append(f"queue[{idx}].recommended_next_action must be one of {sorted(AGENDA_ACTIONS)}")
        if not row.get("agenda_item_id"):
            errors.append(f"queue[{idx}] missing agenda_item_id")
    return errors


def validate_experiment_registry(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    if not isinstance(payload.get("status_ladder"), list):
        errors.append("status_ladder must be a list")
    if not isinstance(payload.get("experiment_ids"), list):
        errors.append("experiment_ids must be a list")
    if not isinstance(payload.get("top_experiment_queue_ids"), list):
        errors.append("top_experiment_queue_ids must be a list")
    return errors


def validate_experiment_items(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    items = payload.get("items")
    if not isinstance(items, list):
        errors.append("items must be a list")
        return errors
    required = {
        "experiment_id",
        "source_run_ids",
        "hypothesis_id",
        "claim_id",
        "experiment_type",
        "title",
        "description",
        "current_status",
        "target_claim_status",
        "priority_score",
        "recommended_method",
        "recommended_query",
        "recommended_challenger_query",
        "success_criteria",
        "failure_criteria",
        "rationale",
    }
    for idx, row in enumerate(items):
        if not isinstance(row, dict):
            errors.append(f"items[{idx}] must be an object")
            continue
        missing = sorted(field for field in required if field not in row)
        if missing:
            errors.append(f"items[{idx}] missing fields: {', '.join(missing)}")
        if not isinstance(row.get("source_run_ids"), list):
            errors.append(f"items[{idx}].source_run_ids must be a list")
        if row.get("target_claim_status") not in CLAIM_STATUS_LADDER:
            errors.append(f"items[{idx}].target_claim_status must be in status ladder")
    return errors


def validate_claim_status_protocol(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    claims = payload.get("claims")
    if not isinstance(claims, list):
        errors.append("claims must be a list")
        return errors
    for idx, row in enumerate(claims):
        if not isinstance(row, dict):
            errors.append(f"claims[{idx}] must be an object")
            continue
        if not row.get("claim_id"):
            errors.append(f"claims[{idx}] missing claim_id")
        protocol = row.get("protocol")
        if not isinstance(protocol, dict):
            errors.append(f"claims[{idx}].protocol must be a dict")
            continue
        if protocol.get("current_claim_status") not in CLAIM_STATUS_LADDER:
            errors.append(f"claims[{idx}].protocol.current_claim_status must be in status ladder")
        if protocol.get("target_claim_status") not in CLAIM_STATUS_LADDER:
            errors.append(f"claims[{idx}].protocol.target_claim_status must be in status ladder")
    return errors


def validate_upgrade_downgrade_rules(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    rules = payload.get("rules")
    if not isinstance(rules, list):
        errors.append("rules must be a list")
        return errors
    for idx, row in enumerate(rules):
        if not isinstance(row, dict):
            errors.append(f"rules[{idx}] must be an object")
            continue
        if not row.get("experiment_id"):
            errors.append(f"rules[{idx}] missing experiment_id")
        if not isinstance(row.get("rules"), dict):
            errors.append(f"rules[{idx}].rules must be a dict")
    return errors


def validate_experiment_queue(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    queue = payload.get("queue")
    if not isinstance(queue, list):
        errors.append("queue must be a list")
        return errors
    for idx, row in enumerate(queue):
        if not isinstance(row, dict):
            errors.append(f"queue[{idx}] must be an object")
            continue
        if not row.get("experiment_id"):
            errors.append(f"queue[{idx}] missing experiment_id")
    return errors


def validate_experiment_program_summary(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    for field in (
        "top_experiments_next",
        "most_upgradeable_claims",
        "most_downgrade_risk_claims",
        "persistent_unresolved_claim_lines",
        "deferred_experiments",
    ):
        if not isinstance(payload.get(field), list):
            errors.append(f"{field} must be a list")
    return errors


def validate_confidence_assessment_report(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    if payload.get("confidence_ladder") != CONFIDENCE_LADDER:
        errors.append("confidence_ladder must match canonical ladder")
    claims = payload.get("claims")
    if not isinstance(claims, list):
        errors.append("claims must be a list")
        return errors
    for idx, row in enumerate(claims):
        if not isinstance(row, dict):
            errors.append(f"claims[{idx}] must be an object")
            continue
        if row.get("confidence_tier") not in CONFIDENCE_LADDER:
            errors.append(f"claims[{idx}].confidence_tier must be in canonical ladder")
        if row.get("correlation_only") and row.get("confidence_tier") == "strongly_supported":
            errors.append(f"claims[{idx}] correlation_only cannot be strongly_supported")
    return errors


def validate_cross_domain_synthesis_report(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    claims = payload.get("claims")
    if not isinstance(claims, list):
        errors.append("claims must be a list")
        return errors
    allowed = {"proof_level", "high_confidence_support", "only_suggestive"}
    for idx, row in enumerate(claims):
        if not isinstance(row, dict):
            errors.append(f"claims[{idx}] must be an object")
            continue
        if not isinstance(row.get("evidence_domains_used"), list):
            errors.append(f"claims[{idx}].evidence_domains_used must be a list")
        if row.get("confidence_classification") not in allowed:
            errors.append(f"claims[{idx}].confidence_classification must be one of {sorted(allowed)}")
    return errors


def validate_research_continuation_decision(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    claims = payload.get("claims")
    if not isinstance(claims, list):
        errors.append("claims must be a list")
        return errors
    for idx, row in enumerate(claims):
        if not isinstance(row, dict):
            errors.append(f"claims[{idx}] must be an object")
            continue
        for field in (
            "continue_research",
            "promote_tracking",
            "demote_tracking",
            "flag_adversarial_followup",
            "require_stronger_verification",
        ):
            if not isinstance(row.get(field), bool):
                errors.append(f"claims[{idx}].{field} must be a bool")
        if not isinstance(row.get("recommended_next_action"), str):
            errors.append(f"claims[{idx}].recommended_next_action must be a string")
    return errors


def validate_mode_capability_manifest(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    if payload.get("mode_label") not in {"fallback", "mixed", "real", "unknown"}:
        errors.append("mode_label must be fallback/mixed/real/unknown")
    if not isinstance(payload.get("plane_modes"), dict):
        errors.append("plane_modes must be a dict")
    if not isinstance(payload.get("capabilities"), dict):
        errors.append("capabilities must be a dict")
    return errors


def validate_adapter_contract_results(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    if not isinstance(payload.get("overall_ok"), bool):
        errors.append("overall_ok must be a bool")
    if not isinstance(payload.get("results"), list):
        errors.append("results must be a list")
    return errors


def validate_structural_parity_report(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    if payload.get("status") not in {"ok", "failed"}:
        errors.append("status must be ok or failed")
    if not isinstance(payload.get("required_artifacts"), list):
        errors.append("required_artifacts must be a list")
    if not isinstance(payload.get("missing_artifacts"), list):
        errors.append("missing_artifacts must be a list")
    return errors


def validate_mode_quality_delta_report(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    if payload.get("mode_label") not in {"fallback", "mixed", "real", "unknown"}:
        errors.append("mode_label must be fallback/mixed/real/unknown")
    if not isinstance(payload.get("deltas"), list):
        errors.append("deltas must be a list")
    return errors


def validate_real_mode_readiness_report(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    if payload.get("readiness") not in {"fallback_only", "mixed_ready", "real_ready", "real_partially_blocked"}:
        errors.append("readiness must be fallback_only/mixed_ready/real_ready/real_partially_blocked")
    if not isinstance(payload.get("blockers"), list):
        errors.append("blockers must be a list")
    if not isinstance(payload.get("checks"), dict):
        errors.append("checks must be a dict")
    return errors


def validate_adversarial_critic_report(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    if not isinstance(payload.get("critic_roles"), list):
        errors.append("critic_roles must be a list")
    objections = payload.get("objections")
    if not isinstance(objections, list):
        errors.append("objections must be a list")
        return errors
    required = {
        "objection_id",
        "critic_role_id",
        "target_hypothesis_id",
        "target_claim_ids",
        "severity",
        "status",
        "rationale",
        "provenance",
    }
    for idx, row in enumerate(objections):
        if not isinstance(row, dict):
            errors.append(f"objections[{idx}] must be an object")
            continue
        missing = sorted(field for field in required if field not in row)
        if missing:
            errors.append(f"objections[{idx}] missing fields: {', '.join(missing)}")
        if not isinstance(row.get("target_claim_ids"), list):
            errors.append(f"objections[{idx}].target_claim_ids must be a list")
    return errors


def validate_alternate_explanations(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    rows = payload.get("alternates")
    if not isinstance(rows, list):
        errors.append("alternates must be a list")
        return errors
    required = {
        "alternate_explanation_id",
        "linked_hypothesis_id",
        "source_type",
        "rationale",
        "driving_claim_ids",
        "triggered_by",
        "viability_score",
        "status",
        "provenance",
    }
    for idx, row in enumerate(rows):
        if not isinstance(row, dict):
            errors.append(f"alternates[{idx}] must be an object")
            continue
        missing = sorted(field for field in required if field not in row)
        if missing:
            errors.append(f"alternates[{idx}] missing fields: {', '.join(missing)}")
        if not isinstance(row.get("driving_claim_ids"), list):
            errors.append(f"alternates[{idx}].driving_claim_ids must be a list")
        if not isinstance(row.get("triggered_by"), list):
            errors.append(f"alternates[{idx}].triggered_by must be a list")
    return errors


def validate_anti_self_confirmation_report(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    checks = payload.get("checks")
    if not isinstance(checks, dict):
        errors.append("checks must be a dict")
    summary = payload.get("summary")
    if not isinstance(summary, dict):
        errors.append("summary must be a dict")
    return errors


def validate_adversarial_score_summary(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    required = (
        "objection_severity",
        "alternate_explanation_viability",
        "self_confirmation_risk",
        "winner_stability_under_attack",
        "confidence_penalty",
        "pre_adversarial_confidence",
        "post_adversarial_confidence",
    )
    for key in required:
        if key not in payload:
            errors.append(f"missing {key}")
    return errors


def validate_winner_survival_report(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    required = (
        "pre_adversarial_winner_hypothesis_id",
        "post_adversarial_winner_hypothesis_id",
        "winner_survived",
        "winner_changed_after_adversarial_review",
        "confidence_reduced",
        "confidence_penalty",
        "objections_raised",
        "alternate_explanations_considered",
    )
    for key in required:
        if key not in payload:
            errors.append(f"missing {key}")
    if not isinstance(payload.get("objections_raised"), list):
        errors.append("objections_raised must be a list")
    if not isinstance(payload.get("alternate_explanations_considered"), list):
        errors.append("alternate_explanations_considered must be a list")
    return errors




def validate_run_registry(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not isinstance(payload.get("runs"), list):
        errors.append("runs must be a list")
        return errors
    required = {
        "run_id",
        "project_id",
        "query",
        "lifecycle_state",
        "mode_label",
        "promotion_decision",
        "review_status",
        "resumability_status",
        "artifact_bundle_locations",
        "parent_run_lineage",
    }
    for idx, row in enumerate(payload.get("runs", [])):
        if not isinstance(row, dict):
            errors.append(f"runs[{idx}] must be an object")
            continue
        missing = sorted(field for field in required if field not in row)
        if missing:
            errors.append(f"runs[{idx}] missing fields: {', '.join(missing)}")
    return errors


def validate_lifecycle_transition_log(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    transitions = payload.get("transitions")
    if not isinstance(transitions, list) or not transitions:
        errors.append("transitions must be a non-empty list")
        return errors
    for idx, row in enumerate(transitions):
        if not isinstance(row, dict):
            errors.append(f"transitions[{idx}] must be an object")
            continue
        for field in ("from_state", "to_state", "reason", "timestamp_utc"):
            if not row.get(field):
                errors.append(f"transitions[{idx}] missing {field}")
    return errors


def validate_resumability_report(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    if not isinstance(payload.get("resumable"), bool):
        errors.append("resumable must be a bool")
    for field in ("resumed_stages", "skipped_stages", "reused_artifacts"):
        if not isinstance(payload.get(field), list):
            errors.append(f"{field} must be a list")
    return errors


def validate_review_queue(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not isinstance(payload.get("items"), list):
        errors.append("items must be a list")
    return errors


def validate_review_packet(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    if not isinstance(payload.get("failed_gates"), list):
        errors.append("failed_gates must be a list")
    if not isinstance(payload.get("unresolved_adversarial_objections"), list):
        errors.append("unresolved_adversarial_objections must be a list")
    if not isinstance(payload.get("promotion_blockers"), list):
        errors.append("promotion_blockers must be a list")
    return errors


def validate_promotion_execution_report(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    if not isinstance(payload.get("executed"), bool):
        errors.append("executed must be a bool")
    if not payload.get("execution_status"):
        errors.append("missing execution_status")
    if not isinstance(payload.get("constraints"), list):
        errors.append("constraints must be a list")
    if not isinstance(payload.get("evidence"), dict):
        errors.append("evidence must be a dict")
    return errors


def validate_operator_summary(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    for field in ("active_runs", "resumable_runs", "awaiting_review", "promotable_runs", "blocked_runs", "promoted_runs"):
        if not isinstance(payload.get(field), list):
            errors.append(f"{field} must be a list")
    return errors

def validate_replay_report(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    required = ("source_run_id", "replay_run_id", "matched_artifacts", "drifted_artifacts", "replay_status", "replay_rationale")
    for field in required:
        if field not in payload:
            errors.append(f"missing {field}")
    if payload.get("replay_status") not in {"replay_match", "replay_drifted", "replay_blocked", "replay_not_requested"}:
        errors.append("replay_status must be one of replay_match/replay_drifted/replay_blocked/replay_not_requested")
    for field in ("matched_artifacts", "drifted_artifacts"):
        if not isinstance(payload.get(field), list):
            errors.append(f"{field} must be a list")
    return errors


def validate_recovery_report(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    if not isinstance(payload.get("failure_modes"), list):
        errors.append("failure_modes must be a list")
    if not isinstance(payload.get("recovery_summary"), dict):
        errors.append("recovery_summary must be a dict")
    for field in ("recoverable_components", "resumed_components", "regenerated_components", "missing_artifacts"):
        if not isinstance(payload.get(field), list):
            errors.append(f"{field} must be a list")
    return errors


def validate_artifact_bundle_manifest(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not payload.get("run_id"):
        errors.append("missing run_id")
    artifacts = payload.get("artifacts")
    if not isinstance(artifacts, list) or not artifacts:
        errors.append("artifacts must be a non-empty list")
        return errors
    required_fields = {"artifact_name", "path", "schema_version", "created_at_utc", "size_bytes", "sha256", "required", "lineage", "exists"}
    for idx, row in enumerate(artifacts):
        if not isinstance(row, dict):
            errors.append(f"artifacts[{idx}] must be an object")
            continue
        missing = sorted(required_fields - set(row))
        if missing:
            errors.append(f"artifacts[{idx}] missing fields: {', '.join(missing)}")
    return errors


def validate_schema_version_registry(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not isinstance(payload.get("required_artifacts"), list):
        errors.append("required_artifacts must be a list")
    if not isinstance(payload.get("optional_artifacts"), list):
        errors.append("optional_artifacts must be a list")
    registry = payload.get("registry")
    if not isinstance(registry, list) or not registry:
        errors.append("registry must be a non-empty list")
    else:
        for idx, row in enumerate(registry):
            if not isinstance(row, dict):
                errors.append(f"registry[{idx}] must be an object")
                continue
            for field in ("artifact_name", "schema_version", "required"):
                if field not in row:
                    errors.append(f"registry[{idx}] missing {field}")
    return errors


def validate_performance_budget_report(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    for field in ("node_count", "rounds_run", "evidence_count", "artifact_count", "artifact_bundle_size_bytes"):
        if not isinstance(payload.get(field), int):
            errors.append(f"{field} must be an int")
    if not isinstance(payload.get("budget_limits"), dict):
        errors.append("budget_limits must be a dict")
    if not isinstance(payload.get("budget_flags"), dict):
        errors.append("budget_flags must be a dict")
    return errors


def validate_release_readiness_report(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if payload.get("release_status") not in {"release_ready", "release_ready_with_warnings", "release_candidate_only", "not_release_ready"}:
        errors.append("release_status must be one of release_ready/release_ready_with_warnings/release_candidate_only/not_release_ready")
    if not isinstance(payload.get("unresolved_blockers"), list):
        errors.append("unresolved_blockers must be a list")
    if not isinstance(payload.get("warnings"), list):
        errors.append("warnings must be a list")
    return errors


def validate_canonical_field_map(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    rows = payload.get("field_mappings")
    if not isinstance(rows, list) or not rows:
        errors.append("field_mappings must be a non-empty list")
        return errors
    for idx, row in enumerate(rows):
        if not isinstance(row, dict):
            errors.append(f"field_mappings[{idx}] must be an object")
            continue
        for field in ("concept", "canonical_field", "aliases"):
            if field not in row:
                errors.append(f"field_mappings[{idx}] missing {field}")
        if not isinstance(row.get("aliases"), list):
            errors.append(f"field_mappings[{idx}].aliases must be a list")
    return errors


def validate_compatibility_check_report(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if payload.get("compatibility_result") not in {"compatible", "incompatible"}:
        errors.append("compatibility_result must be compatible or incompatible")
    checks = payload.get("checks")
    if not isinstance(checks, list) or not checks:
        errors.append("checks must be a non-empty list")
        return errors
    for idx, row in enumerate(checks):
        if not isinstance(row, dict):
            errors.append(f"checks[{idx}] must be an object")
            continue
        if row.get("status") not in {"pass", "fail"}:
            errors.append(f"checks[{idx}].status must be pass or fail")
    return errors


def validate_operator_workflow_summary(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    steps = payload.get("workflow_steps")
    if not isinstance(steps, list) or not steps:
        errors.append("workflow_steps must be a non-empty list")
    if payload.get("workflow_health") not in {"ready", "blocked"}:
        errors.append("workflow_health must be ready or blocked")
    return errors


def validate_release_candidate_report(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if payload.get("release_candidate_status") not in {
        "world_class_release_candidate",
        "strong_release_candidate_with_warnings",
        "not_yet_release_candidate",
    }:
        errors.append(
            "release_candidate_status must be one of "
            "world_class_release_candidate/strong_release_candidate_with_warnings/not_yet_release_candidate"
        )
    if not isinstance(payload.get("dimensions"), dict):
        errors.append("dimensions must be a dict")
    if not isinstance(payload.get("warnings"), list):
        errors.append("warnings must be a list")
    if not isinstance(payload.get("blockers"), list):
        errors.append("blockers must be a list")
    return errors

def validate_all_artifacts(artifacts: dict[str, dict[str, Any]]) -> list[ValidationErrorDetail]:
    validators = {
        "hypotheses": validate_hypotheses,
        "evidence_package": validate_evidence_package,
        "synthesis": validate_synthesis,
        "critique": validate_critique,
        "evidence_gap_records": validate_evidence_gap_records,
        "followup_retrieval_results": validate_followup_retrieval_results,
        "challenger_retrieval_results": validate_challenger_retrieval_results,
        "readjudication_deltas": validate_readjudication_deltas,
        "cross_run_memory_snapshot": validate_cross_run_memory_snapshot,
        "reused_prior_run_items": validate_reused_prior_run_items,
        "carryover_unresolved_items": validate_carryover_unresolved_items,
        "cross_run_delta_summary": validate_cross_run_delta_summary,
        "research_agenda": validate_research_agenda,
        "agenda_items": validate_agenda_items,
        "agenda_priority_scores": validate_agenda_priority_scores,
        "program_summary": validate_program_summary,
        "persistent_carryover_items": validate_persistent_carryover_items,
        "top_priority_action_queue": validate_top_priority_action_queue,
        "experiment_registry": validate_experiment_registry,
        "experiment_items": validate_experiment_items,
        "claim_status_protocol": validate_claim_status_protocol,
        "upgrade_downgrade_rules": validate_upgrade_downgrade_rules,
        "experiment_queue": validate_experiment_queue,
        "experiment_program_summary": validate_experiment_program_summary,
        "confidence_assessment_report": validate_confidence_assessment_report,
        "cross_domain_synthesis_report": validate_cross_domain_synthesis_report,
        "research_continuation_decision": validate_research_continuation_decision,
        "mode_capability_manifest": validate_mode_capability_manifest,
        "adapter_contract_results": validate_adapter_contract_results,
        "structural_parity_report": validate_structural_parity_report,
        "mode_quality_delta_report": validate_mode_quality_delta_report,
        "real_mode_readiness_report": validate_real_mode_readiness_report,
        "benchmark_corpus_manifest": validate_benchmark_corpus_manifest,
        "benchmark_results": validate_benchmark_results,
        "acceptance_gate_results": validate_acceptance_gate_results,
        "promotion_decision_report": validate_promotion_decision_report,
        "trust_signal_summary": validate_trust_signal_summary,
        "adversarial_critic_report": validate_adversarial_critic_report,
        "alternate_explanations": validate_alternate_explanations,
        "anti_self_confirmation_report": validate_anti_self_confirmation_report,
        "adversarial_score_summary": validate_adversarial_score_summary,
        "winner_survival_report": validate_winner_survival_report,
        "run_registry": validate_run_registry,
        "lifecycle_transition_log": validate_lifecycle_transition_log,
        "resumability_report": validate_resumability_report,
        "review_queue": validate_review_queue,
        "review_packet": validate_review_packet,
        "promotion_execution_report": validate_promotion_execution_report,
        "operator_summary": validate_operator_summary,
        "final_result": validate_final_result,
        "run_summary": validate_run_summary,
        "replay_report": validate_replay_report,
        "recovery_report": validate_recovery_report,
        "artifact_bundle_manifest": validate_artifact_bundle_manifest,
        "schema_version_registry": validate_schema_version_registry,
        "performance_budget_report": validate_performance_budget_report,
        "release_readiness_report": validate_release_readiness_report,
        "canonical_field_map": validate_canonical_field_map,
        "compatibility_check_report": validate_compatibility_check_report,
        "operator_workflow_summary": validate_operator_workflow_summary,
        "release_candidate_report": validate_release_candidate_report,
    }
    errors: list[ValidationErrorDetail] = []
    for name, validator in validators.items():
        payload = artifacts.get(name)
        if not isinstance(payload, dict):
            continue
        for message in validator(payload):
            errors.append(ValidationErrorDetail(artifact=name, message=message))
    errors.extend(_cross_artifact_consistency_checks(artifacts))
    return errors


def _cross_artifact_consistency_checks(artifacts: dict[str, dict[str, Any]]) -> list[ValidationErrorDetail]:
    errors: list[ValidationErrorDetail] = []
    available = {name: payload for name, payload in artifacts.items() if isinstance(payload, dict)}
    required_for_cross = {name for name in EXPECTED_ARTIFACTS if name not in HARDENING_ARTIFACTS}
    if not required_for_cross.issubset(set(available)):
        return errors
    run_ids = {payload.get("run_id") for payload in available.values() if payload.get("run_id")}
    if len(run_ids) != 1:
        errors.append(ValidationErrorDetail(artifact="bundle", message="run_id mismatch across artifacts"))
    schema_versions = {
        payload.get("artifact_schema_version")
        for name, payload in available.items()
        if name in {"hypotheses", "evidence_package", "synthesis", "critique"}
    }
    summary_versions = available["final_result"].get("artifact_schema_versions", {})
    expected_versions = set(summary_versions.values()) if isinstance(summary_versions, dict) else set()
    if schema_versions and expected_versions and schema_versions != expected_versions:
        errors.append(ValidationErrorDetail(artifact="bundle", message="artifact schema version mismatch"))

    mode_manifest = available.get("mode_capability_manifest", {})
    readiness = available.get("real_mode_readiness_report", {})
    if mode_manifest.get("run_id") and readiness.get("run_id") and mode_manifest.get("run_id") != readiness.get("run_id"):
        errors.append(ValidationErrorDetail(artifact="bundle", message="mode artifacts run_id mismatch"))
    if mode_manifest.get("mode_label") == "real" and readiness.get("readiness") not in {
        "real_ready",
        "mixed_ready",
        "real_partially_blocked",
    }:
        errors.append(ValidationErrorDetail(artifact="real_mode_readiness_report", message="real mode label must not report fallback_only"))
    if mode_manifest.get("mode_label") == "fallback" and readiness.get("readiness") == "real_ready":
        errors.append(
            ValidationErrorDetail(
                artifact="real_mode_readiness_report",
                message="fallback mode label must not report real_ready",
            )
        )

    evidence_ids = {entry.get("evidence_id") for entry in available["evidence_package"].get("evidence", []) if entry.get("evidence_id")}
    for idx, finding in enumerate(available["synthesis"].get("findings", [])):
        for evidence_id in finding.get("evidence_ids", []):
            if evidence_id not in evidence_ids:
                errors.append(
                    ValidationErrorDetail(
                        artifact="synthesis",
                        message=f"findings[{idx}] references unknown evidence_id {evidence_id}",
                    )
                )

    ranking_ids = {entry.get("hypothesis_id") for entry in available["hypotheses"].get("ranking", [])}
    hypothesis_ids = {entry.get("hypothesis_id") for entry in available["hypotheses"].get("hypotheses", [])}
    if ranking_ids and hypothesis_ids and ranking_ids != hypothesis_ids:
        errors.append(ValidationErrorDetail(artifact="bundle", message="hypothesis ranking ids do not match hypothesis ids"))

    revision_ids = {
        entry.get("hypothesis_id")
        for entry in available["synthesis"].get("revision_stage", {}).get("per_hypothesis_revision", [])
        if isinstance(entry, dict)
    }
    if revision_ids and hypothesis_ids and revision_ids != hypothesis_ids:
        errors.append(ValidationErrorDetail(artifact="bundle", message="revision hypothesis ids do not match hypothesis ids"))

    selected_hypothesis_id = available["final_result"].get("selected_hypothesis_id")
    if selected_hypothesis_id and selected_hypothesis_id not in hypothesis_ids:
        errors.append(ValidationErrorDetail(artifact="final_result", message="selected_hypothesis_id not found in hypotheses"))

    for idx, claim in enumerate(available["final_result"].get("selected_claim_ledger", [])):
        if claim.get("hypothesis_id") != selected_hypothesis_id:
            errors.append(
                ValidationErrorDetail(
                    artifact="final_result",
                    message=f"selected_claim_ledger[{idx}] hypothesis_id does not match selected_hypothesis_id",
                )
            )
        for evidence_id in (
            claim.get("support_evidence_ids", []) + claim.get("contradicting_evidence_ids", []) + claim.get("neutral_evidence_ids", [])
        ):
            if evidence_id not in evidence_ids:
                errors.append(
                    ValidationErrorDetail(
                        artifact="final_result",
                        message=f"selected_claim_ledger[{idx}] references unknown evidence_id {evidence_id}",
                    )
                )

    scorecard = available["final_result"].get("epistemic_scorecard", {})
    for evidence_id in scorecard.get("strongest_supporting_evidence_ids", []):
        if evidence_id not in evidence_ids:
            errors.append(
                ValidationErrorDetail(
                    artifact="final_result",
                    message=f"epistemic_scorecard strongest_supporting_evidence_ids contains unknown evidence_id {evidence_id}",
                )
            )
    for evidence_id in scorecard.get("strongest_contradicting_evidence_ids", []):
        if evidence_id not in evidence_ids:
            errors.append(
                ValidationErrorDetail(
                    artifact="final_result",
                    message=f"epistemic_scorecard strongest_contradicting_evidence_ids contains unknown evidence_id {evidence_id}",
                )
            )

    gap_records = available["evidence_gap_records"].get("records", [])
    gap_ids = {row.get("gap_id") for row in gap_records if isinstance(row, dict) and row.get("gap_id")}
    valid_hypothesis_ids = {entry.get("hypothesis_id") for entry in available["hypotheses"].get("hypotheses", [])}
    valid_claim_ids = {
        claim.get("claim_id")
        for hyp in available["hypotheses"].get("hypotheses", [])
        for claim in hyp.get("claim_ledger", [])
        if isinstance(claim, dict) and claim.get("claim_id")
    }
    for artifact_name in ("followup_retrieval_results", "challenger_retrieval_results"):
        results = available[artifact_name].get("results", [])
        for idx, row in enumerate(results):
            if row.get("gap_id") not in gap_ids:
                errors.append(
                    ValidationErrorDetail(
                        artifact=artifact_name,
                        message=f"results[{idx}] references unknown gap_id {row.get('gap_id')}",
                    )
                )
            if row.get("hypothesis_id") not in valid_hypothesis_ids:
                errors.append(
                    ValidationErrorDetail(
                        artifact=artifact_name,
                        message=f"results[{idx}] references unknown hypothesis_id {row.get('hypothesis_id')}",
                    )
                )
            if row.get("claim_id") not in valid_claim_ids:
                errors.append(
                    ValidationErrorDetail(
                        artifact=artifact_name,
                        message=f"results[{idx}] references unknown claim_id {row.get('claim_id')}",
                    )
                )
            expected_stage = "followup" if artifact_name == "followup_retrieval_results" else "challenger"
            if row.get("stage") != expected_stage:
                errors.append(
                    ValidationErrorDetail(
                        artifact=artifact_name,
                        message=f"results[{idx}] stage must be {expected_stage}",
                    )
                )
    for idx, evidence_item in enumerate(available["evidence_package"].get("evidence", [])):
        provenance = evidence_item.get("adaptive_provenance", {})
        stage = provenance.get("stage")
        if stage not in {"initial", "followup", "challenger"}:
            errors.append(
                ValidationErrorDetail(
                    artifact="evidence_package",
                    message=f"evidence[{idx}] adaptive_provenance.stage must be one of initial/followup/challenger",
                )
            )
        if stage in {"followup", "challenger"}:
            if provenance.get("gap_id") not in gap_ids:
                errors.append(
                    ValidationErrorDetail(
                        artifact="evidence_package",
                        message=f"evidence[{idx}] adaptive provenance references unknown gap_id",
                    )
                )
            if provenance.get("claim_id") not in valid_claim_ids:
                errors.append(
                    ValidationErrorDetail(
                        artifact="evidence_package",
                        message=f"evidence[{idx}] adaptive provenance references unknown claim_id",
                    )
                )

    prior_sources = set(available["reused_prior_run_items"].get("source_run_ids", []))
    delta_sources = set(available["cross_run_delta_summary"].get("source_run_ids", []))
    if prior_sources != delta_sources:
        errors.append(
            ValidationErrorDetail(
                artifact="bundle",
                message="source run IDs mismatch between reused_prior_run_items and cross_run_delta_summary",
            )
        )

    ranked_hyp_ids = {row.get("hypothesis_id") for row in available["hypotheses"].get("ranking", []) if row.get("hypothesis_id")}
    for idx, row in enumerate(available["reused_prior_run_items"].get("seed_hypotheses", [])):
        mapped = row.get("mapped_current_hypothesis_id")
        if mapped and mapped not in ranked_hyp_ids:
            errors.append(
                ValidationErrorDetail(
                    artifact="reused_prior_run_items",
                    message=f"seed_hypotheses[{idx}] mapped_current_hypothesis_id not in current ranking",
                )
            )

    current_claim_ids = {row.get("claim_id") for row in available["final_result"].get("selected_claim_ledger", []) if row.get("claim_id")}
    for idx, row in enumerate(available["carryover_unresolved_items"].get("items", [])):
        lineage = row.get("lineage", {}) if isinstance(row.get("lineage"), dict) else {}
        mapped_claim_id = lineage.get("current_claim_id") or row.get("mapped_current_claim_id")
        if mapped_claim_id and mapped_claim_id not in current_claim_ids:
            errors.append(
                ValidationErrorDetail(
                    artifact="carryover_unresolved_items",
                    message=f"items[{idx}] maps to unknown current claim id",
                )
            )
    for idx, row in enumerate(available["readjudication_deltas"].get("deltas", [])):
        if row.get("hypothesis_id") not in valid_hypothesis_ids:
            errors.append(
                ValidationErrorDetail(
                    artifact="readjudication_deltas",
                    message=f"deltas[{idx}] references unknown hypothesis_id {row.get('hypothesis_id')}",
                )
            )
        for cidx, claim_delta in enumerate(row.get("claim_deltas", [])):
            if claim_delta.get("claim_id") not in valid_claim_ids:
                errors.append(
                    ValidationErrorDetail(
                        artifact="readjudication_deltas",
                        message=f"deltas[{idx}].claim_deltas[{cidx}] references unknown claim_id",
                    )
                )

    agenda_items = available["agenda_items"].get("items", [])
    agenda_ids = [row.get("agenda_item_id") for row in agenda_items if isinstance(row, dict)]
    if len(agenda_ids) != len(set(agenda_ids)):
        errors.append(ValidationErrorDetail(artifact="agenda_items", message="agenda_item_id values must be unique"))

    summary_item_ids = set(available["research_agenda"].get("agenda_item_ids", []))
    if summary_item_ids and summary_item_ids != set(agenda_ids):
        errors.append(
            ValidationErrorDetail(
                artifact="research_agenda",
                message="research_agenda.agenda_item_ids must exactly match agenda_items items",
            )
        )

    score_ids = {row.get("agenda_item_id") for row in available["agenda_priority_scores"].get("scores", []) if isinstance(row, dict)}
    if score_ids and score_ids != set(agenda_ids):
        errors.append(
            ValidationErrorDetail(
                artifact="agenda_priority_scores",
                message="agenda_priority_scores must include one score row per agenda item",
            )
        )

    queue_ids = {row.get("agenda_item_id") for row in available["top_priority_action_queue"].get("queue", []) if isinstance(row, dict)}
    if not queue_ids.issubset(set(agenda_ids)):
        errors.append(
            ValidationErrorDetail(
                artifact="top_priority_action_queue",
                message="queue includes unknown agenda_item_id",
            )
        )

    for idx, row in enumerate(agenda_items):
        if not isinstance(row, dict):
            continue
        if row.get("claim_id") and row.get("claim_id") not in valid_claim_ids:
            errors.append(
                ValidationErrorDetail(
                    artifact="agenda_items",
                    message=f"items[{idx}] references unknown claim_id {row.get('claim_id')}",
                )
            )
        hyp_id = row.get("hypothesis_id")
        if hyp_id and hyp_id not in valid_hypothesis_ids and row.get("item_type") not in {"revisit_rejected_hypothesis"}:
            errors.append(
                ValidationErrorDetail(
                    artifact="agenda_items",
                    message=f"items[{idx}] references unknown hypothesis_id {hyp_id}",
                )
            )
        if row.get("recommended_next_action") not in AGENDA_ACTIONS:
            errors.append(
                ValidationErrorDetail(
                    artifact="agenda_items",
                    message=f"items[{idx}] recommended_next_action is invalid",
                )
            )

    program_summary_queue = {
        row.get("agenda_item_id") for row in available["program_summary"].get("action_queue", []) if isinstance(row, dict)
    }
    if program_summary_queue and not program_summary_queue.issubset(set(agenda_ids)):
        errors.append(
            ValidationErrorDetail(
                artifact="program_summary",
                message="program_summary.action_queue includes unknown agenda_item_id",
            )
        )

    experiment_items = available["experiment_items"].get("items", [])
    experiment_ids = {row.get("experiment_id") for row in experiment_items if isinstance(row, dict)}
    registry_ids = set(available["experiment_registry"].get("experiment_ids", []))
    if registry_ids and registry_ids != experiment_ids:
        errors.append(
            ValidationErrorDetail(
                artifact="experiment_registry",
                message="experiment_registry.experiment_ids must exactly match experiment_items ids",
            )
        )
    queue_ids = {row.get("experiment_id") for row in available["experiment_queue"].get("queue", []) if isinstance(row, dict)}
    if queue_ids and not queue_ids.issubset(experiment_ids):
        errors.append(
            ValidationErrorDetail(
                artifact="experiment_queue",
                message="experiment_queue includes unknown experiment_id",
            )
        )
    protocol_ids = {
        exp_id
        for row in available["claim_status_protocol"].get("claims", [])
        if isinstance(row, dict)
        for exp_id in row.get("linked_experiment_ids", [])
    }
    if protocol_ids and not protocol_ids.issubset(experiment_ids):
        errors.append(
            ValidationErrorDetail(
                artifact="claim_status_protocol",
                message="claim_status_protocol references unknown experiment_id",
            )
        )
    rule_ids = {row.get("experiment_id") for row in available["upgrade_downgrade_rules"].get("rules", []) if isinstance(row, dict)}
    if rule_ids and not rule_ids.issubset(experiment_ids):
        errors.append(
            ValidationErrorDetail(
                artifact="upgrade_downgrade_rules",
                message="upgrade_downgrade_rules includes unknown experiment_id",
            )
        )

    manifest_cases = available["benchmark_corpus_manifest"].get("cases", [])
    result_cases = available["benchmark_results"].get("case_results", [])
    manifest_case_ids = {row.get("case_id") for row in manifest_cases if isinstance(row, dict)}
    result_case_ids = {row.get("case_id") for row in result_cases if isinstance(row, dict)}
    if manifest_case_ids and result_case_ids and manifest_case_ids != result_case_ids:
        errors.append(
            ValidationErrorDetail(
                artifact="benchmark_results",
                message="benchmark_results.case_results must exactly match benchmark_corpus_manifest case_ids",
            )
        )
    manifest_families = {row.get("family") for row in manifest_cases if isinstance(row, dict)}
    result_families = {row.get("family") for row in available["benchmark_results"].get("family_summary", []) if isinstance(row, dict)}
    if manifest_families and result_families and not result_families.issubset(manifest_families):
        errors.append(
            ValidationErrorDetail(
                artifact="benchmark_results",
                message="benchmark_results.family_summary includes unknown family",
            )
        )
    gates = available["acceptance_gate_results"].get("gates", [])
    gate_ids = {row.get("gate_id") for row in gates if isinstance(row, dict)}
    failed_gate_ids = set(available["acceptance_gate_results"].get("failed_gate_ids", []))
    if failed_gate_ids and not failed_gate_ids.issubset(gate_ids):
        errors.append(
            ValidationErrorDetail(
                artifact="acceptance_gate_results",
                message="failed_gate_ids must be drawn from gates[].gate_id",
            )
        )
    adversarial_objections = available["adversarial_critic_report"].get("objections", [])
    alternates = available["alternate_explanations"].get("alternates", [])
    pre_winner = available["winner_survival_report"].get("pre_adversarial_winner_hypothesis_id")
    post_winner = available["winner_survival_report"].get("post_adversarial_winner_hypothesis_id")
    if pre_winner and pre_winner not in valid_hypothesis_ids:
        errors.append(ValidationErrorDetail(artifact="winner_survival_report", message="pre winner hypothesis id not found"))
    if post_winner and post_winner not in valid_hypothesis_ids:
        errors.append(ValidationErrorDetail(artifact="winner_survival_report", message="post winner hypothesis id not found"))
    objection_ids = set()
    critic_roles = set(available["adversarial_critic_report"].get("critic_roles", []))
    alternate_ids = set()
    for idx, row in enumerate(adversarial_objections):
        oid = row.get("objection_id")
        if oid in objection_ids:
            errors.append(
                ValidationErrorDetail(artifact="adversarial_critic_report", message=f"duplicate objection_id at objections[{idx}]")
            )
        objection_ids.add(oid)
        if row.get("critic_role_id") not in critic_roles:
            errors.append(
                ValidationErrorDetail(
                    artifact="adversarial_critic_report", message=f"objections[{idx}] critic_role_id missing from critic_roles"
                )
            )
        if row.get("target_hypothesis_id") not in valid_hypothesis_ids:
            errors.append(
                ValidationErrorDetail(artifact="adversarial_critic_report", message=f"objections[{idx}] references unknown hypothesis_id")
            )
        for claim_id in row.get("target_claim_ids", []):
            if claim_id and claim_id not in valid_claim_ids:
                errors.append(
                    ValidationErrorDetail(
                        artifact="adversarial_critic_report", message=f"objections[{idx}] references unknown claim_id {claim_id}"
                    )
                )
    for idx, row in enumerate(alternates):
        aid = row.get("alternate_explanation_id")
        if aid in alternate_ids:
            errors.append(
                ValidationErrorDetail(artifact="alternate_explanations", message=f"duplicate alternate_explanation_id at alternates[{idx}]")
            )
        alternate_ids.add(aid)
        linked = row.get("linked_hypothesis_id")
        if linked and linked not in valid_hypothesis_ids:
            errors.append(
                ValidationErrorDetail(
                    artifact="alternate_explanations", message=f"alternates[{idx}] references unknown linked_hypothesis_id"
                )
            )
        for claim_id in row.get("driving_claim_ids", []):
            if claim_id and claim_id not in valid_claim_ids:
                errors.append(
                    ValidationErrorDetail(
                        artifact="alternate_explanations", message=f"alternates[{idx}] references unknown claim_id {claim_id}"
                    )
                )
    anti_checks = available["anti_self_confirmation_report"].get("checks", {})
    strong_obj = anti_checks.get("strongest_objection_not_yet_resolved", {})
    if strong_obj and strong_obj.get("objection_id") and strong_obj.get("objection_id") not in objection_ids:
        errors.append(
            ValidationErrorDetail(
                artifact="anti_self_confirmation_report", message="strongest objection id not found in adversarial_critic_report"
            )
        )
    strong_alt = anti_checks.get("strongest_alternate_explanation_still_viable", {})
    if strong_alt and strong_alt.get("alternate_explanation_id") and strong_alt.get("alternate_explanation_id") not in alternate_ids:
        errors.append(
            ValidationErrorDetail(
                artifact="anti_self_confirmation_report", message="strongest alternate explanation id not found in alternate_explanations"
            )
        )
    score = available["adversarial_score_summary"]
    expected_penalty = score.get("confidence_penalty")
    if available["winner_survival_report"].get("confidence_penalty") != expected_penalty:
        errors.append(
            ValidationErrorDetail(artifact="winner_survival_report", message="confidence_penalty mismatch with adversarial_score_summary")
        )
    if available["final_result"].get("selected_hypothesis_id") != post_winner:
        errors.append(
            ValidationErrorDetail(artifact="final_result", message="selected_hypothesis_id must match winner_survival_report post winner")
        )

    promotion_evidence = available["promotion_decision_report"].get("evidence", {})
    execution = available["promotion_execution_report"]
    if execution.get("promotion_decision") != available["promotion_decision_report"].get("decision"):
        errors.append(ValidationErrorDetail(artifact="promotion_execution_report", message="promotion decision mismatch"))
    review_status = available["review_packet"].get("review_status")
    lifecycle_state = available["lifecycle_transition_log"].get("current_state")
    if review_status == "queued" and lifecycle_state not in {"archived", "review_required", "blocked", "resumable"}:
        errors.append(
            ValidationErrorDetail(
                artifact="lifecycle_transition_log",
                message="queued review requires review-related lifecycle state",
            )
        )
    continuation_source = available["resumability_report"].get("continuation_source_run_id")
    if continuation_source:
        lineage_union = {
            lineage
            for r in available["run_registry"].get("runs", [])
            if isinstance(r, dict)
            for lineage in r.get("parent_run_lineage", [])
        }
        if continuation_source not in lineage_union:
            errors.append(ValidationErrorDetail(artifact="run_registry", message="continuation source missing from parent lineage"))
    registry_rows = {row.get("run_id"): row for row in available["run_registry"].get("runs", []) if isinstance(row, dict)}
    row = registry_rows.get(available["final_result"].get("run_id"))
    if row:
        if row.get("promotion_decision") != available["promotion_decision_report"].get("decision"):
            errors.append(ValidationErrorDetail(artifact="run_registry", message="registry promotion_decision mismatch"))
        if row.get("resumability_status") != available["resumability_report"].get("resumability_status"):
            errors.append(ValidationErrorDetail(artifact="run_registry", message="registry resumability_status mismatch"))
    if available["resumability_report"].get("resumable") and not available["resumability_report"].get("reused_artifacts"):
        errors.append(ValidationErrorDetail(artifact="resumability_report", message="resumable true requires reused_artifacts"))
    decision_failed = set(promotion_evidence.get("failed_gate_ids", [])) if isinstance(promotion_evidence, dict) else set()
    if decision_failed and decision_failed != failed_gate_ids:
        errors.append(
            ValidationErrorDetail(
                artifact="promotion_decision_report",
                message="promotion decision evidence failed_gate_ids must match acceptance gate results",
            )
        )

    schema_registry = available.get("schema_version_registry", {})
    registry_rows = schema_registry.get("registry", []) if isinstance(schema_registry, dict) else []
    registry_map = {row.get("artifact_name"): row.get("schema_version") for row in registry_rows if isinstance(row, dict)}
    required_names = set(schema_registry.get("required_artifacts", [])) if isinstance(schema_registry, dict) else set()
    manifest = available.get("artifact_bundle_manifest", {})
    manifest_rows = manifest.get("artifacts", []) if isinstance(manifest, dict) else []
    for required in required_names:
        if required not in available:
            errors.append(
                ValidationErrorDetail(
                    artifact="schema_version_registry",
                    message=f"required artifact missing from bundle: {required}",
                )
            )

    for name in EXPECTED_ARTIFACTS:
        payload = available.get(name, {})
        version = payload.get("artifact_schema_version") if isinstance(payload, dict) else None
        if name in registry_map and version and registry_map[name] and version != registry_map[name]:
            errors.append(ValidationErrorDetail(artifact="schema_version_registry", message=f"schema version mismatch for {name}"))

    for row in manifest_rows:
        if not isinstance(row, dict):
            continue
        if row.get("required") and not row.get("exists"):
            errors.append(
                ValidationErrorDetail(
                    artifact="artifact_bundle_manifest",
                    message=f"required artifact missing on disk: {row.get('artifact_name')}",
                )
            )
        schema_v = row.get("schema_version")
        artifact_name = row.get("artifact_name")
        if artifact_name in registry_map and schema_v and registry_map[artifact_name] and schema_v != registry_map[artifact_name]:
            errors.append(
                ValidationErrorDetail(
                    artifact="artifact_bundle_manifest",
                    message=f"schema registry linkage mismatch for {artifact_name}",
                )
            )

    if isinstance(available.get("release_readiness_report"), dict) and isinstance(available.get("replay_report"), dict):
        if available.get("release_readiness_report", {}).get("replay_status") != available.get("replay_report", {}).get("replay_status"):
            errors.append(ValidationErrorDetail(artifact="release_readiness_report", message="replay_status must match replay_report"))

    if isinstance(available.get("release_readiness_report"), dict):
        if available.get("release_readiness_report", {}).get("run_id") != available.get("final_result", {}).get("run_id"):
            errors.append(ValidationErrorDetail(artifact="release_readiness_report", message="run_id must match final_result"))
    if isinstance(available.get("release_candidate_report"), dict):
        release_report = available.get("release_candidate_report", {})
        if release_report.get("run_id") != available.get("final_result", {}).get("run_id"):
            errors.append(ValidationErrorDetail(artifact="release_candidate_report", message="run_id must match final_result"))
        if release_report.get("release_candidate_status") == "world_class_release_candidate" and release_report.get("blockers"):
            errors.append(
                ValidationErrorDetail(
                    artifact="release_candidate_report",
                    message="world_class_release_candidate must not include blockers",
                )
            )
    canonical = available.get("canonical_field_map", {})
    if isinstance(canonical, dict):
        mapped = {row.get("concept") for row in canonical.get("field_mappings", []) if isinstance(row, dict)}
        if "confidence" in mapped and not isinstance(available.get("final_result", {}).get("epistemic_scorecard"), dict):
            errors.append(
                ValidationErrorDetail(
                    artifact="canonical_field_map",
                    message="confidence mapping requires final_result.epistemic_scorecard",
                )
            )
    compatibility = available.get("compatibility_check_report", {})
    if isinstance(compatibility, dict) and compatibility.get("compatibility_result") == "incompatible":
        if available.get("release_candidate_report", {}).get("release_candidate_status") == "world_class_release_candidate":
            errors.append(
                ValidationErrorDetail(
                    artifact="release_candidate_report",
                    message="world_class_release_candidate requires compatible compatibility_check_report",
                )
            )

    lineage_replay_source = available.get("replay_report", {}).get("source_run_id")
    if lineage_replay_source and lineage_replay_source != available.get("replay_report", {}).get("replay_run_id"):
        parents = set()
        for row in available.get("run_registry", {}).get("runs", []):
            if isinstance(row, dict) and row.get("run_id") == available.get("final_result", {}).get("run_id"):
                parents = set(row.get("parent_run_lineage", []))
                break
        if parents and lineage_replay_source not in parents:
            errors.append(
                ValidationErrorDetail(
                    artifact="replay_report",
                    message="source_run_id not present in run_registry parent_run_lineage",
                )
            )

    confidence_rows = available.get("confidence_assessment_report", {}).get("claims", [])
    continuation_rows = available.get("research_continuation_decision", {}).get("claims", [])
    continuation_map = {
        row.get("claim_id"): row for row in continuation_rows if isinstance(row, dict) and row.get("claim_id")
    }
    for row in confidence_rows:
        if not isinstance(row, dict):
            continue
        claim_id = row.get("claim_id")
        if row.get("correlation_only") and row.get("confidence_tier") in {"proven", "strongly_supported"}:
            errors.append(
                ValidationErrorDetail(
                    artifact="confidence_assessment_report",
                    message="correlation_only claim cannot be promoted to proven/strongly_supported",
                )
            )
        if claim_id in continuation_map:
            continuation = continuation_map[claim_id]
            if row.get("confidence_tier") == "contradicted" and continuation.get("continue_research"):
                errors.append(
                    ValidationErrorDetail(
                        artifact="research_continuation_decision",
                        message="contradicted claims cannot recommend continue_research=true",
                    )
                )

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
        if name in {"run_registry", "review_queue", "operator_summary"}:
            file = Path(artifacts_dir) / f"{name}.json"
        else:
            file = run_dir / f"{name}.json"
        if file.exists():
            artifacts[name] = json.loads(file.read_text(encoding="utf-8"))
    return artifacts


def write_mode_quality_delta_report(
    *,
    run_id: str,
    artifact_schema_version: str,
    mode_label: str,
    deltas: list[dict[str, Any]],
) -> dict[str, Any]:
    return {
        "run_id": run_id,
        "artifact_schema_version": artifact_schema_version,
        "mode_label": mode_label,
        "deltas": deltas,
        "comparison_available": bool(deltas),
    }


def compare_runs_payload(left: dict[str, dict[str, Any]], right: dict[str, dict[str, Any]]) -> dict[str, Any]:
    report: dict[str, Any] = {"changed_artifacts": [], "artifact_diffs": {}, "highlights": {}}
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
        report["highlights"][artifact] = _artifact_highlight(artifact, left_payload, right_payload)
    report["is_identical"] = not report["changed_artifacts"]
    return report


def _artifact_highlight(artifact: str, left_payload: dict[str, Any], right_payload: dict[str, Any]) -> dict[str, Any]:
    if artifact == "evidence_package":
        left_ids = [item.get("evidence_id") for item in left_payload.get("evidence", [])]
        right_ids = [item.get("evidence_id") for item in right_payload.get("evidence", [])]
        return {
            "left_count": len(left_ids),
            "right_count": len(right_ids),
            "only_left": sorted(set(left_ids) - set(right_ids)),
            "only_right": sorted(set(right_ids) - set(left_ids)),
        }
    if artifact == "synthesis":
        left_claims = [item.get("claim") for item in left_payload.get("findings", [])]
        right_claims = [item.get("claim") for item in right_payload.get("findings", [])]
        left_ledger = left_payload.get("revision_stage", {}).get("per_hypothesis_revision", [])
        right_ledger = right_payload.get("revision_stage", {}).get("per_hypothesis_revision", [])
        return {
            "left_findings": len(left_claims),
            "right_findings": len(right_claims),
            "claim_changed": left_claims != right_claims,
            "left_revision_rows": len(left_ledger),
            "right_revision_rows": len(right_ledger),
            "adjudication_changed": [
                {
                    "hypothesis_id": left_row.get("hypothesis_id"),
                    "left_verdict": left_row.get("adjudication", {}).get("verdict"),
                    "right_verdict": right_row.get("adjudication", {}).get("verdict"),
                }
                for left_row, right_row in zip(left_ledger, right_ledger)
                if left_row.get("adjudication", {}).get("verdict") != right_row.get("adjudication", {}).get("verdict")
            ],
        }
    if artifact == "critique":
        return {
            "left_verdict": left_payload.get("verdict"),
            "right_verdict": right_payload.get("verdict"),
            "left_uncertainty_flags": left_payload.get("uncertainty_flags", []),
            "right_uncertainty_flags": right_payload.get("uncertainty_flags", []),
        }
    if artifact == "adversarial_critic_report":
        left_obj = left_payload.get("objections", [])
        right_obj = right_payload.get("objections", [])
        left_ids = {row.get("objection_id") for row in left_obj if isinstance(row, dict)}
        right_ids = {row.get("objection_id") for row in right_obj if isinstance(row, dict)}
        return {
            "left_count": len(left_obj),
            "right_count": len(right_obj),
            "new_objections": sorted(right_ids - left_ids),
            "resolved_or_removed_objections": sorted(left_ids - right_ids),
        }
    if artifact == "alternate_explanations":
        left_rows = left_payload.get("alternates", [])
        right_rows = right_payload.get("alternates", [])
        left_map = {row.get("alternate_explanation_id"): row for row in left_rows if isinstance(row, dict)}
        right_map = {row.get("alternate_explanation_id"): row for row in right_rows if isinstance(row, dict)}
        shared = sorted(set(left_map) & set(right_map))
        viability_changes = [
            {
                "alternate_explanation_id": key,
                "left_viability": left_map[key].get("viability_score"),
                "right_viability": right_map[key].get("viability_score"),
            }
            for key in shared
            if left_map[key].get("viability_score") != right_map[key].get("viability_score")
        ]
        return {
            "left_count": len(left_rows),
            "right_count": len(right_rows),
            "new_alternates": sorted(set(right_map) - set(left_map)),
            "dropped_alternates": sorted(set(left_map) - set(right_map)),
            "viability_changes": viability_changes[:20],
        }
    if artifact == "anti_self_confirmation_report":
        return {
            "left_risk": left_payload.get("summary", {}).get("self_confirmation_risk"),
            "right_risk": right_payload.get("summary", {}).get("self_confirmation_risk"),
            "left_winner_changed": left_payload.get("checks", {}).get("winner_changed_after_adversarial_review"),
            "right_winner_changed": right_payload.get("checks", {}).get("winner_changed_after_adversarial_review"),
        }
    if artifact == "adversarial_score_summary":
        return {
            "left_self_confirmation_risk": left_payload.get("self_confirmation_risk"),
            "right_self_confirmation_risk": right_payload.get("self_confirmation_risk"),
            "left_confidence_penalty": left_payload.get("confidence_penalty"),
            "right_confidence_penalty": right_payload.get("confidence_penalty"),
            "left_winner_stability_under_attack": left_payload.get("winner_stability_under_attack"),
            "right_winner_stability_under_attack": right_payload.get("winner_stability_under_attack"),
        }
    if artifact == "winner_survival_report":
        return {
            "left_pre_winner": left_payload.get("pre_adversarial_winner_hypothesis_id"),
            "right_pre_winner": right_payload.get("pre_adversarial_winner_hypothesis_id"),
            "left_post_winner": left_payload.get("post_adversarial_winner_hypothesis_id"),
            "right_post_winner": right_payload.get("post_adversarial_winner_hypothesis_id"),
            "left_confidence_penalty": left_payload.get("confidence_penalty"),
            "right_confidence_penalty": right_payload.get("confidence_penalty"),
        }
    if artifact == "final_result":
        left_scorecard = left_payload.get("epistemic_scorecard", {})
        right_scorecard = right_payload.get("epistemic_scorecard", {})
        return {
            "left_claims": len(left_payload.get("claims", [])),
            "right_claims": len(right_payload.get("claims", [])),
            "left_run_fingerprint": left_payload.get("run_metadata", {}).get("run_fingerprint"),
            "right_run_fingerprint": right_payload.get("run_metadata", {}).get("run_fingerprint"),
            "left_selected_hypothesis_id": left_payload.get("selected_hypothesis_id"),
            "right_selected_hypothesis_id": right_payload.get("selected_hypothesis_id"),
            "claim_verdict_changes": {
                "left": left_scorecard.get("selected_claim_verdicts", []),
                "right": right_scorecard.get("selected_claim_verdicts", []),
            },
            "support_contradiction_balance": {
                "left_supporting": left_scorecard.get("strongest_supporting_evidence_ids", []),
                "right_supporting": right_scorecard.get("strongest_supporting_evidence_ids", []),
                "left_contradicting": left_scorecard.get("strongest_contradicting_evidence_ids", []),
                "right_contradicting": right_scorecard.get("strongest_contradicting_evidence_ids", []),
            },
            "confidence_rationale": {
                "left": left_scorecard.get("final_confidence_rationale"),
                "right": right_scorecard.get("final_confidence_rationale"),
            },
            "adaptive_reasoning_summary": {
                "left": left_payload.get("adaptive_reasoning_summary", {}),
                "right": right_payload.get("adaptive_reasoning_summary", {}),
            },
        }

    if artifact == "cross_run_memory_snapshot":
        return {
            "left_source_query": left_payload.get("query"),
            "right_source_query": right_payload.get("query"),
            "left_unresolved_claims": len(left_payload.get("unresolved_claims", [])),
            "right_unresolved_claims": len(right_payload.get("unresolved_claims", [])),
            "left_stop_reasons": left_payload.get("stop_reasons", []),
            "right_stop_reasons": right_payload.get("stop_reasons", []),
        }
    if artifact == "reused_prior_run_items":
        return {
            "left_source_runs": left_payload.get("source_run_ids", []),
            "right_source_runs": right_payload.get("source_run_ids", []),
            "left_seed_hypotheses": len(left_payload.get("seed_hypotheses", [])),
            "right_seed_hypotheses": len(right_payload.get("seed_hypotheses", [])),
            "left_watchlist": len(left_payload.get("watchlist_unresolved_claims", [])),
            "right_watchlist": len(right_payload.get("watchlist_unresolved_claims", [])),
        }
    if artifact == "carryover_unresolved_items":
        left_items = left_payload.get("items", [])
        right_items = right_payload.get("items", [])
        return {
            "left_count": len(left_items),
            "right_count": len(right_items),
            "left_resolved": len([row for row in left_items if row.get("carryover_status") == "resolved"]),
            "right_resolved": len([row for row in right_items if row.get("carryover_status") == "resolved"]),
        }
    if artifact == "cross_run_delta_summary":
        return {
            "left_reused_hypotheses_count": left_payload.get("reused_hypotheses_count"),
            "right_reused_hypotheses_count": right_payload.get("reused_hypotheses_count"),
            "left_selected_hypothesis": left_payload.get("current_selected_hypothesis_id"),
            "right_selected_hypothesis": right_payload.get("current_selected_hypothesis_id"),
            "left_stop_reason_diff": left_payload.get("stop_reason_diff", {}),
            "right_stop_reason_diff": right_payload.get("stop_reason_diff", {}),
        }
    if artifact == "research_agenda":
        return {
            "left_item_count": left_payload.get("item_count"),
            "right_item_count": right_payload.get("item_count"),
            "left_top_queue_ids": left_payload.get("top_priority_action_queue", []),
            "right_top_queue_ids": right_payload.get("top_priority_action_queue", []),
        }
    if artifact == "agenda_items":
        left_items = left_payload.get("items", [])
        right_items = right_payload.get("items", [])
        left_map = {row.get("agenda_item_id"): row for row in left_items if isinstance(row, dict)}
        right_map = {row.get("agenda_item_id"): row for row in right_items if isinstance(row, dict)}
        shared = set(left_map) & set(right_map)
        priority_changes = [
            {
                "agenda_item_id": key,
                "left_priority": left_map[key].get("priority_score"),
                "right_priority": right_map[key].get("priority_score"),
            }
            for key in sorted(shared)
            if left_map[key].get("priority_score") != right_map[key].get("priority_score")
        ][:20]
        action_changes = [
            {
                "agenda_item_id": key,
                "left_action": left_map[key].get("recommended_next_action"),
                "right_action": right_map[key].get("recommended_next_action"),
            }
            for key in sorted(shared)
            if left_map[key].get("recommended_next_action") != right_map[key].get("recommended_next_action")
        ][:20]
        return {
            "left_count": len(left_items),
            "right_count": len(right_items),
            "resolved_items": sorted(set(left_map) - set(right_map))[:20],
            "new_items": sorted(set(right_map) - set(left_map))[:20],
            "priority_changes": priority_changes,
            "action_changes": action_changes,
        }
    if artifact == "agenda_priority_scores":
        return {
            "left_count": len(left_payload.get("scores", [])),
            "right_count": len(right_payload.get("scores", [])),
            "formula_version": {
                "left": left_payload.get("formula_version"),
                "right": right_payload.get("formula_version"),
            },
        }
    if artifact == "persistent_carryover_items":
        left_items = left_payload.get("items", [])
        right_items = right_payload.get("items", [])
        return {
            "left_count": len(left_items),
            "right_count": len(right_items),
            "left_categories": sorted({row.get("category") for row in left_items if isinstance(row, dict)}),
            "right_categories": sorted({row.get("category") for row in right_items if isinstance(row, dict)}),
        }
    if artifact == "top_priority_action_queue":
        return {
            "left_queue": left_payload.get("queue", []),
            "right_queue": right_payload.get("queue", []),
        }
    if artifact == "experiment_registry":
        return {
            "left_item_count": left_payload.get("item_count"),
            "right_item_count": right_payload.get("item_count"),
            "left_queue_ids": left_payload.get("top_experiment_queue_ids", []),
            "right_queue_ids": right_payload.get("top_experiment_queue_ids", []),
        }
    if artifact == "experiment_items":
        left_items = left_payload.get("items", [])
        right_items = right_payload.get("items", [])
        left_map = {row.get("experiment_id"): row for row in left_items if isinstance(row, dict)}
        right_map = {row.get("experiment_id"): row for row in right_items if isinstance(row, dict)}
        shared = set(left_map) & set(right_map)
        priority_changes = [
            {
                "experiment_id": key,
                "left_priority": left_map[key].get("priority_score"),
                "right_priority": right_map[key].get("priority_score"),
            }
            for key in sorted(shared)
            if left_map[key].get("priority_score") != right_map[key].get("priority_score")
        ][:20]
        status_path_changes = [
            {
                "experiment_id": key,
                "left_target": left_map[key].get("target_claim_status"),
                "right_target": right_map[key].get("target_claim_status"),
            }
            for key in sorted(shared)
            if left_map[key].get("target_claim_status") != right_map[key].get("target_claim_status")
        ][:20]
        return {
            "left_count": len(left_items),
            "right_count": len(right_items),
            "new_items": sorted(set(right_map) - set(left_map))[:20],
            "resolved_items": sorted(set(left_map) - set(right_map))[:20],
            "priority_changes": priority_changes,
            "status_path_changes": status_path_changes,
        }
    if artifact == "upgrade_downgrade_rules":
        return {
            "left_rule_count": len(left_payload.get("rules", [])),
            "right_rule_count": len(right_payload.get("rules", [])),
        }
    if artifact == "experiment_queue":
        return {
            "left_queue_ids": [row.get("experiment_id") for row in left_payload.get("queue", []) if isinstance(row, dict)],
            "right_queue_ids": [row.get("experiment_id") for row in right_payload.get("queue", []) if isinstance(row, dict)],
        }
    if artifact == "experiment_program_summary":
        return {
            "left_top_next": [row.get("experiment_id") for row in left_payload.get("top_experiments_next", []) if isinstance(row, dict)],
            "right_top_next": [row.get("experiment_id") for row in right_payload.get("top_experiments_next", []) if isinstance(row, dict)],
            "left_persistent_unresolved": left_payload.get("persistent_unresolved_claim_lines", []),
            "right_persistent_unresolved": right_payload.get("persistent_unresolved_claim_lines", []),
            "left_deferred": left_payload.get("deferred_experiments", []),
            "right_deferred": right_payload.get("deferred_experiments", []),
        }

    if artifact == "program_summary":
        return {
            "left_unresolved": left_payload.get("what_remains_unresolved"),
            "right_unresolved": right_payload.get("what_remains_unresolved"),
            "left_top": left_payload.get("what_matters_most_next", []),
            "right_top": right_payload.get("what_matters_most_next", []),
            "left_deferred": left_payload.get("should_be_deferred", []),
            "right_deferred": right_payload.get("should_be_deferred", []),
        }
    if artifact == "benchmark_results":
        return {
            "left_pass_rate": left_payload.get("pass_rate"),
            "right_pass_rate": right_payload.get("pass_rate"),
            "left_case_count": left_payload.get("case_count"),
            "right_case_count": right_payload.get("case_count"),
            "left_pass_count": left_payload.get("pass_count"),
            "right_pass_count": right_payload.get("pass_count"),
            "left_families": left_payload.get("family_summary", []),
            "right_families": right_payload.get("family_summary", []),
        }
    if artifact == "acceptance_gate_results":
        return {
            "left_failed_gate_ids": left_payload.get("failed_gate_ids", []),
            "right_failed_gate_ids": right_payload.get("failed_gate_ids", []),
            "left_all_passed": left_payload.get("all_passed"),
            "right_all_passed": right_payload.get("all_passed"),
        }
    if artifact == "promotion_decision_report":
        return {
            "left_decision": left_payload.get("decision"),
            "right_decision": right_payload.get("decision"),
            "left_evidence": left_payload.get("evidence", {}),
            "right_evidence": right_payload.get("evidence", {}),
        }
    if artifact == "trust_signal_summary":
        return {
            "left_confidence_discipline": left_payload.get("confidence_discipline_score"),
            "right_confidence_discipline": right_payload.get("confidence_discipline_score"),
            "left_contradiction_handling": left_payload.get("contradiction_handling_score"),
            "right_contradiction_handling": right_payload.get("contradiction_handling_score"),
            "left_agenda_quality": left_payload.get("agenda_quality_score"),
            "right_agenda_quality": right_payload.get("agenda_quality_score"),
        }
    if artifact == "run_summary":
        return {
            "left_node_progress": left_payload.get("node_progress", []),
            "right_node_progress": right_payload.get("node_progress", []),
            "left_generated_at_utc": left_payload.get("generated_at_utc"),
            "right_generated_at_utc": right_payload.get("generated_at_utc"),
            "left_epistemic": left_payload.get("epistemic_scorecard", {}),
            "right_epistemic": right_payload.get("epistemic_scorecard", {}),
            "adaptive_reasoning_summary": {
                "left": left_payload.get("adaptive_reasoning_summary", {}),
                "right": right_payload.get("adaptive_reasoning_summary", {}),
            },
        }
    if artifact in {"evidence_gap_records", "followup_retrieval_results", "challenger_retrieval_results", "readjudication_deltas"}:
        left_rows = left_payload.get("records", left_payload.get("results", left_payload.get("deltas", [])))
        right_rows = right_payload.get("records", right_payload.get("results", right_payload.get("deltas", [])))
        return {
            "left_count": len(left_rows),
            "right_count": len(right_rows),
            "left_ids": sorted(
                str(item.get("gap_id") or item.get("query_id") or item.get("hypothesis_id")) for item in left_rows if isinstance(item, dict)
            )[:20],
            "right_ids": sorted(
                str(item.get("gap_id") or item.get("query_id") or item.get("hypothesis_id"))
                for item in right_rows
                if isinstance(item, dict)
            )[:20],
        }
    if artifact == "hypotheses":
        return {
            "left_hypothesis_count": len(left_payload.get("hypotheses", [])),
            "right_hypothesis_count": len(right_payload.get("hypotheses", [])),
            "left_selected_hypothesis_id": left_payload.get("selected_hypothesis_id"),
            "right_selected_hypothesis_id": right_payload.get("selected_hypothesis_id"),
            "left_verdicts": [h.get("hypothesis_adjudication", {}).get("verdict") for h in left_payload.get("hypotheses", [])],
            "right_verdicts": [h.get("hypothesis_adjudication", {}).get("verdict") for h in right_payload.get("hypotheses", [])],
        }
    if artifact == "lifecycle_transition_log":
        return {
            "left_state": left_payload.get("current_state"),
            "right_state": right_payload.get("current_state"),
            "left_transition_count": len(left_payload.get("transitions", [])),
            "right_transition_count": len(right_payload.get("transitions", [])),
        }
    if artifact == "review_queue":
        left_ids = {row.get("run_id") for row in left_payload.get("items", []) if isinstance(row, dict)}
        right_ids = {row.get("run_id") for row in right_payload.get("items", []) if isinstance(row, dict)}
        return {"newly_queued": sorted(right_ids - left_ids), "cleared_from_queue": sorted(left_ids - right_ids)}
    if artifact == "resumability_report":
        return {
            "left_resumable": left_payload.get("resumable"),
            "right_resumable": right_payload.get("resumable"),
            "left_source": left_payload.get("continuation_source_run_id"),
            "right_source": right_payload.get("continuation_source_run_id"),
        }
    if artifact == "promotion_execution_report":
        return {
            "left_status": left_payload.get("execution_status"),
            "right_status": right_payload.get("execution_status"),
            "left_executed": left_payload.get("executed"),
            "right_executed": right_payload.get("executed"),
        }
    if artifact == "operator_summary":
        return {
            "left_blocked": len(left_payload.get("blocked_runs", [])),
            "right_blocked": len(right_payload.get("blocked_runs", [])),
            "left_promotable": len(left_payload.get("promotable_runs", [])),
            "right_promotable": len(right_payload.get("promotable_runs", [])),
        }
    if artifact == "replay_report":
        return {
            "left_status": left_payload.get("replay_status"),
            "right_status": right_payload.get("replay_status"),
            "left_drifted": left_payload.get("drifted_artifacts", []),
            "right_drifted": right_payload.get("drifted_artifacts", []),
        }
    if artifact == "recovery_report":
        return {
            "left_failure_modes": left_payload.get("failure_modes", []),
            "right_failure_modes": right_payload.get("failure_modes", []),
            "left_missing_artifacts": left_payload.get("missing_artifacts", []),
            "right_missing_artifacts": right_payload.get("missing_artifacts", []),
        }
    if artifact == "artifact_bundle_manifest":
        return {
            "left_tracked_count": left_payload.get("tracked_count"),
            "right_tracked_count": right_payload.get("tracked_count"),
            "left_required_count": left_payload.get("required_count"),
            "right_required_count": right_payload.get("required_count"),
        }
    if artifact == "schema_version_registry":
        return {
            "left_required_artifacts": left_payload.get("required_artifacts", []),
            "right_required_artifacts": right_payload.get("required_artifacts", []),
            "left_registry_count": len(left_payload.get("registry", [])),
            "right_registry_count": len(right_payload.get("registry", [])),
        }
    if artifact == "performance_budget_report":
        return {
            "left_node_count": left_payload.get("node_count"),
            "right_node_count": right_payload.get("node_count"),
            "left_rounds": left_payload.get("rounds_run"),
            "right_rounds": right_payload.get("rounds_run"),
            "left_bundle_size": left_payload.get("artifact_bundle_size_bytes"),
            "right_bundle_size": right_payload.get("artifact_bundle_size_bytes"),
            "left_budget_flags": left_payload.get("budget_flags", {}),
            "right_budget_flags": right_payload.get("budget_flags", {}),
        }
    if artifact == "release_readiness_report":
        return {
            "left_release_status": left_payload.get("release_status"),
            "right_release_status": right_payload.get("release_status"),
            "left_blockers": left_payload.get("unresolved_blockers", []),
            "right_blockers": right_payload.get("unresolved_blockers", []),
        }
    if artifact == "canonical_field_map":
        left_rows = left_payload.get("field_mappings", [])
        right_rows = right_payload.get("field_mappings", [])
        return {
            "left_count": len(left_rows),
            "right_count": len(right_rows),
            "concepts_left": sorted([row.get("concept") for row in left_rows if isinstance(row, dict)]),
            "concepts_right": sorted([row.get("concept") for row in right_rows if isinstance(row, dict)]),
        }
    if artifact == "compatibility_check_report":
        return {
            "left_result": left_payload.get("compatibility_result"),
            "right_result": right_payload.get("compatibility_result"),
            "left_fail_checks": len([row for row in left_payload.get("checks", []) if row.get("status") == "fail"]),
            "right_fail_checks": len([row for row in right_payload.get("checks", []) if row.get("status") == "fail"]),
        }
    if artifact == "operator_workflow_summary":
        return {
            "left_workflow_health": left_payload.get("workflow_health"),
            "right_workflow_health": right_payload.get("workflow_health"),
            "left_steps": left_payload.get("workflow_steps", []),
            "right_steps": right_payload.get("workflow_steps", []),
        }
    if artifact == "release_candidate_report":
        return {
            "left_status": left_payload.get("release_candidate_status"),
            "right_status": right_payload.get("release_candidate_status"),
            "left_blockers": left_payload.get("blockers", []),
            "right_blockers": right_payload.get("blockers", []),
            "left_warnings": left_payload.get("warnings", []),
            "right_warnings": right_payload.get("warnings", []),
        }
    return {}
