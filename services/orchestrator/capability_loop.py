"""Standing capability-discovery and learning-efficiency experiment loop (Issue #66).

Implements the stable Rabbit Research contract:
    capability_candidate -> challenger_analysis -> experiment_proposal -> outcome_update

Boundaries enforced by construction:
- Not a second brain, scheduler, or durable control plane.
- No self-generated hypothesis is promoted as fact merely because this worker proposed it.
- No silent production mutation or permission expansion (`promotion_allowed` is always False).
- Rejected/deferred candidates are retained in rejection memory and may be retested only
  when a material condition change (hardware, software, data, model, or requirement) occurs.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from typing import Any

CANDIDATE_SOURCE_CLASSES: frozenset[str] = frozenset(
    {
        "new_tool_or_model",
        "repeated_failure",
        "manual_work",
        "weak_evidence_or_retrieval",
        "resource_bottleneck",
        "project_outcome",
        "upstream_release",
    }
)

OUTCOME_VERDICTS: frozenset[str] = frozenset({"CANDIDATE_WIN", "REJECTED", "DEFERRED", "INCONCLUSIVE"})

MATERIAL_CHANGE_CLASSES: frozenset[str] = frozenset({"hardware", "software", "data", "model", "requirement"})


@dataclass(frozen=True)
class CapabilityCandidate:
    """One proposed new ability or learning-method improvement."""

    candidate_id: str
    title: str
    source_class: str
    domain: str
    hypothesis: str
    expected_gain: str
    baseline_ref: str
    reusable_cross_domain: bool = False
    transfer_assumptions: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.candidate_id.strip():
            raise ValueError("candidate_id must be non-empty")
        if self.source_class not in CANDIDATE_SOURCE_CLASSES:
            raise ValueError(f"unsupported source_class: {self.source_class}")
        if not self.hypothesis.strip() or not self.baseline_ref.strip():
            raise ValueError("hypothesis and baseline_ref are required")
        if self.reusable_cross_domain and not self.transfer_assumptions:
            raise ValueError("cross-domain candidates must declare explicit transfer_assumptions")


@dataclass(frozen=True)
class ChallengerAnalysis:
    """Adversarial review requiring alternatives and counter-evidence, not only support."""

    candidate_id: str
    alternatives_considered: tuple[str, ...]
    counter_evidence: tuple[str, ...]
    failure_modes: tuple[str, ...]
    supporting_evidence: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.alternatives_considered:
            raise ValueError("challenger_analysis must include at least one alternative")
        if not self.counter_evidence:
            raise ValueError("challenger_analysis must include explicit counter_evidence")
        if not self.failure_modes:
            raise ValueError("challenger_analysis must include explicit failure_modes")


@dataclass(frozen=True)
class ExperimentProposal:
    """Bounded baseline-vs-candidate experiment contract for Rabbit Local execution."""

    proposal_id: str
    candidate_id: str
    baseline_config: str
    candidate_config: str
    success_criteria: tuple[str, ...]
    failure_criteria: tuple[str, ...]
    rollback_path: str
    max_wall_seconds: int
    max_ram_mib: int
    requires_owner_promotion_gate: bool = True
    silent_production_mutation: bool = False

    def __post_init__(self) -> None:
        if not self.success_criteria or not self.failure_criteria:
            raise ValueError("both success_criteria and failure_criteria are required")
        if not self.rollback_path.strip():
            raise ValueError("rollback_path is required")
        if self.max_wall_seconds <= 0 or self.max_ram_mib <= 0:
            raise ValueError("resource bounds must be strictly positive")
        if not self.requires_owner_promotion_gate or self.silent_production_mutation:
            raise ValueError("silent production mutation is prohibited; promotion must remain owner-gated")


@dataclass(frozen=True)
class LearningEfficiencyMetrics:
    """Measured learning-efficiency dimensions from a bounded experiment."""

    time_to_evidence_sec: float
    duplicate_work_rate: float
    source_diversity_score: float
    contradiction_discovery_rate: float
    experiment_yield: float
    resource_cost_delta_pct: float
    human_intervention_count: int
    regression_count: int
    reusable_skill_gain: float

    def __post_init__(self) -> None:
        if self.time_to_evidence_sec < 0:
            raise ValueError("time_to_evidence_sec must be non-negative")
        for name, value in (
            ("duplicate_work_rate", self.duplicate_work_rate),
            ("source_diversity_score", self.source_diversity_score),
            ("contradiction_discovery_rate", self.contradiction_discovery_rate),
            ("experiment_yield", self.experiment_yield),
        ):
            if not (0.0 <= value <= 1.0):
                raise ValueError(f"{name} must be in [0.0, 1.0]")
        if self.human_intervention_count < 0 or self.regression_count < 0:
            raise ValueError("counts must be non-negative")


@dataclass(frozen=True)
class OutcomeUpdate:
    """Measured experiment outcome and rejection/deferment memory record."""

    proposal_id: str
    candidate_id: str
    verdict: str
    reason: str
    metrics: LearningEfficiencyMetrics
    run_receipt_ref: str
    promoted_automatically: bool = False

    def __post_init__(self) -> None:
        if self.verdict not in OUTCOME_VERDICTS:
            raise ValueError(f"unsupported verdict: {self.verdict}")
        if not self.reason.strip() or not self.run_receipt_ref.strip():
            raise ValueError("reason and run_receipt_ref are required")
        if self.promoted_automatically:
            raise ValueError("worker outcomes may never auto-promote to production")


@dataclass
class RejectionMemoryRegistry:
    """Retains rejected/deferred candidates and gates retests on material condition changes."""

    records: dict[str, OutcomeUpdate] = field(default_factory=dict)

    def record_outcome(self, outcome: OutcomeUpdate) -> None:
        if outcome.verdict in {"REJECTED", "DEFERRED"}:
            self.records[outcome.candidate_id] = outcome

    def can_retest(
        self,
        candidate_id: str,
        *,
        material_change_class: str | None = None,
        change_evidence: str = "",
    ) -> tuple[bool, str]:
        prior = self.records.get(candidate_id)
        if prior is None:
            return True, "no_prior_rejection_record"
        if material_change_class not in MATERIAL_CHANGE_CLASSES or not change_evidence.strip():
            return (
                False,
                f"retest_blocked: previously {prior.verdict} ({prior.reason}); "
                "requires material_change_class in {hardware, software, data, model, requirement} "
                "plus non-empty change_evidence",
            )
        return (
            True,
            f"retest_allowed_material_{material_change_class}_change: {change_evidence.strip()}",
        )


def build_rabbit_evidence_packet(
    *,
    candidate: CapabilityCandidate,
    challenger: ChallengerAnalysis,
    proposal: ExperimentProposal,
    outcome: OutcomeUpdate | None = None,
) -> dict[str, Any]:
    """Assemble a Rabbit Local / Rabbit Evidence compatible deterministic packet."""

    if challenger.candidate_id != candidate.candidate_id:
        raise ValueError("challenger.candidate_id mismatch")
    if proposal.candidate_id != candidate.candidate_id:
        raise ValueError("proposal.candidate_id mismatch")
    if outcome is not None and (outcome.candidate_id != candidate.candidate_id or outcome.proposal_id != proposal.proposal_id):
        raise ValueError("outcome identifier mismatch")

    payload: dict[str, Any] = {
        "schema": "rabbit_research_capability_loop_v1",
        "authority_boundary": {
            "worker_role": "rabbit_research",
            "execution_owner": "rabbit_local",
            "durable_state_owner": "rabbit_brain",
            "auto_promotion_allowed": False,
        },
        "capability_candidate": asdict(candidate),
        "challenger_analysis": asdict(challenger),
        "experiment_proposal": asdict(proposal),
        "outcome_update": asdict(outcome) if outcome is not None else None,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    payload["packet_sha256"] = hashlib.sha256(encoded).hexdigest()
    return payload
