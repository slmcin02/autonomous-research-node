from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from services.common.model import ModelMixin, dict_field, list_field


@dataclass
class ClaimRef(ModelMixin):
    claim_id: str
    text: str
    status: str = "proposed"
    confidence: float = 0.5
    evidence_ids: list[str] = list_field()
    opposing_evidence_ids: list[str] = list_field()
    uncertainty_notes: str | None = None
    formalizable: bool = False
    causal_status: str = "not_applicable"


@dataclass
class RunState(ModelMixin):
    run_id: str
    user_query: str
    project_id: str | None = None
    subqueries: list[str] = list_field()
    evidence_packet_ids: list[str] = list_field()
    candidate_claims: list[ClaimRef] = list_field()
    planner_notes: str | None = None
    analyst_notes: str | None = None
    critic_notes: str | None = None
    causal_notes: str | None = None
    formal_notes: str | None = None
    execution_notes: str | None = None
    archive_id: str | None = None
    next_action: str | None = None
    human_review_required: bool = False
    errors: list[str] = list_field()
    node_progress: list[str] = list_field()
    artifact_paths: dict[str, str] = dict_field()
    evidence_package: dict[str, Any] = dict_field()
    synthesis_output: dict[str, Any] = dict_field()
    critique_output: dict[str, Any] = dict_field()
    run_metadata: dict[str, Any] = dict_field()
    hypotheses: list[dict[str, Any]] = list_field()
    selected_hypothesis_id: str | None = None
    hypothesis_ranking: list[dict[str, Any]] = list_field()
    evidence_gap_records: list[dict[str, Any]] = list_field()
    followup_retrieval_results: list[dict[str, Any]] = list_field()
    challenger_retrieval_results: list[dict[str, Any]] = list_field()
    readjudication_deltas: list[dict[str, Any]] = list_field()
    adaptive_reasoning_summary: dict[str, Any] = dict_field()
    bootstrap_prior_run_ids: list[str] = list_field()
    bootstrap_limit: int = 3
    continuation_source_run_id: str | None = None
    continuation_rationale: str | None = None
    resumed_stages: list[str] = list_field()
    skipped_stages: list[str] = list_field()
    reused_artifacts: list[str] = list_field()
    review_outcome: str | None = None
    lifecycle_state: str | None = None
    promotion_execution_status: str | None = None
    prior_run_memory_snapshots: list[dict[str, Any]] = list_field()
    reused_prior_run_items: dict[str, Any] = dict_field()
    carryover_unresolved_items: list[dict[str, Any]] = list_field()
    cross_run_delta_summary: dict[str, Any] = dict_field()
    research_agenda: dict[str, Any] = dict_field()
    agenda_items: list[dict[str, Any]] = list_field()
    agenda_priority_scores: list[dict[str, Any]] = list_field()
    program_summary: dict[str, Any] = dict_field()
    persistent_carryover_items: list[dict[str, Any]] = list_field()
    top_priority_action_queue: list[dict[str, Any]] = list_field()
    experiment_registry: dict[str, Any] = dict_field()
    experiment_items: list[dict[str, Any]] = list_field()
    claim_status_protocol: list[dict[str, Any]] = list_field()
    upgrade_downgrade_rules: list[dict[str, Any]] = list_field()
    experiment_queue: list[dict[str, Any]] = list_field()
    experiment_program_summary: dict[str, Any] = dict_field()
    confidence_assessment_report: dict[str, Any] = dict_field()
    cross_domain_synthesis_report: dict[str, Any] = dict_field()
    research_continuation_decision: dict[str, Any] = dict_field()
    adversarial_critic_report: dict[str, Any] = dict_field()
    alternate_explanations: dict[str, Any] = dict_field()
    anti_self_confirmation_report: dict[str, Any] = dict_field()
    adversarial_score_summary: dict[str, Any] = dict_field()
    winner_survival_report: dict[str, Any] = dict_field()


@dataclass
class EvidencePacket(ModelMixin):
    evidence_id: str
    source_type: str
    source_id: str
    title: str
    locator: dict[str, Any]
    text: str
    score: float
    retrieval_mode: str
    timestamp_ingested: str
    metadata: dict[str, Any] = dict_field()


@dataclass
class ClaimRecord(ModelMixin):
    claim_id: str
    statement: str
    status: str
    confidence: float
    domain: str = "general"
    uncertainty_notes: str | None = None
    formalizable: bool = False
    causal_status: str = "not_applicable"
    evidence_for: list[str] = list_field()
    evidence_against: list[str] = list_field()
    created_at: str = datetime.now(timezone.utc).isoformat()
    updated_at: str = datetime.now(timezone.utc).isoformat()


@dataclass
class RunRequest(ModelMixin):
    query: str
    project_id: str | None = None
    prior_run_ids: list[str] = list_field()
    bootstrap_limit: int = 3
    continue_from_run_id: str | None = None
    resume_stages: list[str] = list_field()
    continuation_rationale: str | None = None
    review_outcome: str | None = None


@dataclass
class IngestRequest(ModelMixin):
    documents: list[dict[str, Any]]


@dataclass
class HypothesisRecord(ModelMixin):
    hypothesis_id: str
    statement: str
    rationale: str
    status: str = "candidate"
    support_score: float = 0.0
    confidence: float = 0.0
    contradiction_flag: bool = False
    coverage_gap: str = "unknown"
