"""A bounded, read-only connection-discovery kernel for Research Node.

This module deliberately contains no file I/O, networking, job scheduler,
plugin invocation, database connection, or code/permission modification.
Results are *research proposals*, not verified causal findings or calibrated
probabilities. The owner of records remains the existing evidence ledger.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from math import isfinite, log1p
from typing import Literal, get_args

Stance = Literal["SUPPORT", "REFUTE", "MENTION", "IRRELEVANT", "UNKNOWN"]
Predicate = Literal[
    "MENTIONS", "CLAIMS", "DERIVED_FROM", "SAME_ORIGIN_AS",
    "POSSIBLY_SAME_ENTITY", "SAME_AS_CONFIRMED", "PRECEDES",
    "TEMPORALLY_OVERLAPS", "GEOGRAPHICALLY_NEAR",
    "SEMANTICALLY_SIMILAR", "SHARES_MECHANISM", "SUPPORTS_CLAIM",
    "CONTRADICTS_CLAIM", "PREDICTS", "TESTED_BY", "REFUTED_BY",
    "HYPOTHESIZES_CAUSE", "CAUSAL_EFFECT_ESTIMATED",
]


def parse_utc(value: str) -> datetime:
    """Use strictly timezone-qualified event/capture times, never local clocks."""
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, AttributeError) as exc:
        raise ValueError("invalid_datetime") from exc
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError("timestamp_requires_timezone")
    return dt.astimezone(timezone.utc)


@dataclass(frozen=True)
class EvidenceRecord:
    evidence_id: str
    project_id: str
    source_uri: str
    source_family_id: str | None
    primary_source_id: str | None
    published_utc: str | None
    captured_utc: str | None
    source_span_id: str | None
    stance: Stance
    independently_adjudicated: bool
    retrieval_score: float | None = None  # Retrieval relevance, NEVER evidence truth.
    rank: int | None = None
    valid_from_utc: str | None = None
    valid_until_utc: str | None = None
    revoked: bool = False


@dataclass(frozen=True)
class ClaimAssessment:
    claim_id: str
    project_id: str
    status: str
    independent_support_families: int
    independent_refutation_families: int
    merely_mentioned_families: int
    unverified_items: int
    excluded_future_items: int
    revoked_or_stale_items: int
    truth_probability: None
    causal_proven: bool
    reasons: tuple[str, ...]
    schema_version: str = "connection-evidence-v1"


def _blocked(claim_id: str, project_id: str, reason: str, *, status: str = "BLOCKED_SCOPE") -> ClaimAssessment:
    return ClaimAssessment(claim_id, project_id, status, 0, 0, 0, 0, 0, 0, None, False, (reason,))


def _family(record: EvidenceRecord) -> str | None:
    # A publisher name is not an origin family. Untraceable lineage cannot
    # contribute to independent support until a primary origin is recorded.
    if not record.source_family_id or not record.primary_source_id:
        return None
    return f"{record.project_id}:{record.primary_source_id}:{record.source_family_id}"


def _lineage_stances(records: list[EvidenceRecord]) -> dict[tuple[str, str, str], set[Stance]]:
    """Union aliases by shared primary origin OR source family, transitively.

    Neither a changed syndication label nor multiple primary labels within
    one documented family can fabricate independent corroboration.
    """
    Key = tuple[str, str, str]
    parent: dict[Key, Key] = {}

    def find(key: Key) -> Key:
        while parent[key] != key:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key

    def link(a: Key, b: Key) -> None:
        parent.setdefault(a, a)
        parent.setdefault(b, b)
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)

    for item in records:
        assert item.primary_source_id and item.source_family_id
        primary = (item.project_id, "primary", item.primary_source_id)
        family = (item.project_id, "family", item.source_family_id)
        link(primary, family)

    grouped: dict[Key, set[Stance]] = defaultdict(set)
    for item in records:
        assert item.primary_source_id
        grouped[find((item.project_id, "primary", item.primary_source_id))].add(item.stance)
    return grouped


VALID_PREDICATES = frozenset(get_args(Predicate))


def _eligible(record: EvidenceRecord, cutoff: datetime) -> tuple[bool, str]:
    if record.revoked:
        return False, "stale"
    if record.published_utc is None or record.captured_utc is None:
        return False, "unverified"
    try:
        published = parse_utc(record.published_utc)
        captured = parse_utc(record.captured_utc)
        valid_from = parse_utc(record.valid_from_utc) if record.valid_from_utc is not None else None
        valid_until = parse_utc(record.valid_until_utc) if record.valid_until_utc is not None else None
    except (ValueError, TypeError):
        return False, "unverified"
    if valid_from is not None and valid_until is not None and valid_from > valid_until:
        return False, "unverified"
    if valid_until is not None and valid_until < cutoff:
        return False, "stale"
    if valid_from is not None and valid_from > cutoff:
        return False, "future"
    if published > cutoff or captured > cutoff:
        return False, "future"
    if captured < published:
        return False, "unverified"
    if not record.evidence_id or not record.source_uri or not record.source_span_id:
        return False, "unverified"
    if not record.independently_adjudicated or _family(record) is None:
        return False, "unverified"
    if record.stance not in {"SUPPORT", "REFUTE", "MENTION", "IRRELEVANT", "UNKNOWN"}:
        return False, "unverified"
    return True, "eligible"


def assess_claim(
    claim_id: str,
    project_id: str,
    evidence: list[EvidenceRecord],
    *,
    as_of_utc: str,
    allowed_projects: frozenset[str],
) -> ClaimAssessment:
    """Count independent reviewed source families without inferring truth.

    A foreign project aborts the complete operation, rather than returning a
    sanitized partial result that might reveal private source existence.
    """
    if project_id not in allowed_projects:
        return _blocked(claim_id, project_id, "claim_scope_not_authorized")
    if any(e.project_id != project_id or e.project_id not in allowed_projects for e in evidence):
        return _blocked(claim_id, project_id, "cross_project_source_denied")

    cutoff = parse_utc(as_of_utc)
    eligible_records: list[EvidenceRecord] = []
    seen_ids: dict[str, EvidenceRecord] = {}
    future = unverified = stale = 0
    for item in evidence:
        previous = seen_ids.get(item.evidence_id)
        if previous is not None:
            if previous != item:
                return _blocked(claim_id, project_id, "duplicate_evidence_id_conflict", status="BLOCKED_EVIDENCE")
            continue
        seen_ids[item.evidence_id] = item
        eligible, why = _eligible(item, cutoff)
        if not eligible:
            if why == "future":
                future += 1
            elif why == "stale":
                stale += 1
            else:
                unverified += 1
            continue
        eligible_records.append(item)

    families = _lineage_stances(eligible_records)
    conflicted = {f for f, stances in families.items() if "SUPPORT" in stances and "REFUTE" in stances}
    supports = {f for f, stances in families.items() if "SUPPORT" in stances and f not in conflicted}
    refutes = {f for f, stances in families.items() if "REFUTE" in stances and f not in conflicted}
    mentions = {f for f, stances in families.items() if "MENTION" in stances and not ({"SUPPORT", "REFUTE"} & stances)}
    reasons: list[str] = []
    if conflicted:
        reasons.append("conflicting_stance_same_source_family")
    if future:
        reasons.append("future_evidence_excluded")
    if unverified:
        reasons.append("unverified_or_unattributed_evidence_excluded")
    if stale:
        reasons.append("revoked_or_stale_evidence_excluded")
    if refutes:
        status = "DISPUTED_CANDIDATE"
    elif len(supports) >= 2:
        status = "MULTISOURCE_CANDIDATE"
    elif supports:
        status = "SINGLE_SOURCE_CANDIDATE"
    else:
        status = "UNSUPPORTED_CANDIDATE"
    reasons.append("source_count_is_not_proof_or_calibrated_probability")
    return ClaimAssessment(
        claim_id, project_id, status, len(supports), len(refutes), len(mentions),
        unverified, future, stale, None, False, tuple(reasons),
    )


@dataclass(frozen=True)
class ConnectionEdge:
    edge_id: str
    project_id: str
    subject_id: str
    object_id: str
    predicate: Predicate
    evidence_ids: tuple[str, ...]
    created_utc: str
    revoked: bool = False
    valid_until_utc: str | None = None


@dataclass(frozen=True)
class ProvisionalFinding:
    candidate_id: str
    project_id: str
    subject_id: str
    object_id: str
    bridge_id: str
    relationship_types: tuple[str, str]
    source_evidence_ids: tuple[str, ...]
    independent_source_families: int
    priority_score: float  # Heuristic ranking only, NEVER truth probability.
    status: Literal["PROPOSED"]
    causal_proven: bool
    truth_probability: None
    next_test: str
    schema_version: str = "connection-candidate-v1"


def build_connection_candidates(
    evidence: list[EvidenceRecord],
    edges: list[ConnectionEdge],
    *,
    as_of_utc: str,
    allowed_projects: frozenset[str],
    max_candidates: int = 100,
) -> list[ProvisionalFinding]:
    """Build bounded two-hop connection *proposals* from approved records.

    The projection creates no persistent graph and does not infer identity,
    a mechanism, a positive finding, or causality from shared neighbors.
    """
    if max_candidates < 0 or max_candidates > 1000:
        raise ValueError("invalid_candidate_limit")
    if not allowed_projects or any(e.project_id not in allowed_projects for e in evidence):
        return []
    if any(e.project_id not in allowed_projects for e in edges):
        return []
    cutoff = parse_utc(as_of_utc)
    seen_evidence: dict[str, EvidenceRecord] = {}
    for item in evidence:
        prior = seen_evidence.get(item.evidence_id)
        if prior is not None and prior != item:
            return []
        seen_evidence[item.evidence_id] = item
    reviewed = {
        e.evidence_id: e for e in evidence
        if e.project_id in allowed_projects and _eligible(e, cutoff)[0]
    }
    # Refuse conflicting identifiers before building any candidate paths.
    seen_edges: dict[str, ConnectionEdge] = {}
    for edge in edges:
        if not edge.edge_id:
            continue
        previous = seen_edges.get(edge.edge_id)
        if previous is not None and previous != edge:
            return []
        seen_edges[edge.edge_id] = edge

    adjacency: dict[tuple[str, str], list[ConnectionEdge]] = defaultdict(list)
    deg: Counter[tuple[str, str]] = Counter()
    for edge in seen_edges.values():
        if edge.revoked or not edge.edge_id or not edge.subject_id or not edge.object_id:
            continue
        if edge.predicate not in VALID_PREDICATES:
            continue
        if edge.subject_id == edge.object_id:
            continue
        try:
            created = parse_utc(edge.created_utc)
            valid_until = parse_utc(edge.valid_until_utc) if edge.valid_until_utc else None
        except (ValueError, TypeError):
            continue
        if created > cutoff or (valid_until is not None and valid_until < cutoff):
            continue
        if valid_until is not None and valid_until < created:
            continue
        ids = set(edge.evidence_ids)
        if not ids or not ids.issubset(reviewed):
            continue
        if any(reviewed[evidence_id].project_id != edge.project_id for evidence_id in ids):
            continue
        for vertex in (edge.subject_id, edge.object_id):
            adjacency[(edge.project_id, vertex)].append(edge)
            deg[(edge.project_id, vertex)] += 1

    proposals: dict[str, ProvisionalFinding] = {}
    for (project_id, bridge), neighbor_edges in sorted(adjacency.items()):
        # Keep a bounded candidate build even when encountering a huge hub.
        if len(neighbor_edges) > 200:
            continue
        for i, one in enumerate(neighbor_edges):
            a = one.object_id if one.subject_id == bridge else one.subject_id
            for two in neighbor_edges[i + 1 :]:
                c = two.object_id if two.subject_id == bridge else two.subject_id
                if a == c:
                    continue
                subject, obj = sorted((a, c))
                signatures = tuple(sorted((one.predicate, two.predicate)))
                fingerprint = (
                    f"{project_id}\x1f{subject}\x1f{bridge}\x1f{obj}"
                    f"\x1f{signatures[0]}\x1f{signatures[1]}"
                )
                candidate_id = "link-" + sha256(fingerprint.encode("utf-8")).hexdigest()[:20]
                union_ids = tuple(sorted(set(one.evidence_ids + two.evidence_ids)))
                independent_families = len(_lineage_stances([reviewed[i] for i in union_ids]))
                # Higher-degree bridges are less informative; no claim about
                # a calibrated probability is attached to this priority.
                priority = round(
                    max(0.0, min(1.0, 0.35 + 0.12 * min(independent_families, 3) - 0.05 * log1p(deg[(project_id, bridge)]))),
                    5,
                )
                proposed = ProvisionalFinding(
                    candidate_id, project_id, subject, obj, bridge,
                    signatures, union_ids, independent_families, priority,
                    "PROPOSED", False, None,
                    "verify_identity_then_run_randomized_control_and_seek_independent_refutation",
                )
                existing = proposals.get(candidate_id)
                if existing is None or (priority, signatures) > (existing.priority_score, existing.relationship_types):
                    proposals[candidate_id] = proposed
    return sorted(proposals.values(), key=lambda p: (-p.priority_score, p.candidate_id))[:max_candidates]


@dataclass(frozen=True)
class FalsificationPlan:
    candidate_id: str
    preregistration_id: str
    alternative_explanation: str
    negative_control: str
    outcome_measure: str
    as_of_utc: str
    execution_authorized: bool = False


def build_falsification_plan(candidate: ProvisionalFinding, *, as_of_utc: str) -> FalsificationPlan:
    cutoff = parse_utc(as_of_utc).isoformat()
    digest = sha256(f"{candidate.candidate_id}\x1f{cutoff}\x1fnull-v1".encode()).hexdigest()[:16]
    return FalsificationPlan(
        candidate_id=candidate.candidate_id,
        preregistration_id="experiment-" + digest,
        alternative_explanation="shared_neighbor_or_common_source_without_shared_mechanism",
        negative_control="randomized_control_preserving_source_family_and_time_distribution",
        outcome_measure="heldout_independent_evidence_precision_and_control_false_positive_rate",
        as_of_utc=cutoff,
    )


@dataclass(frozen=True)
class ResearchBudget:
    max_candidates: int = 20
    max_experiment_proposals: int = 10

    def __post_init__(self) -> None:
        if not 0 <= self.max_candidates <= 1000 or not 0 <= self.max_experiment_proposals <= 1000:
            raise ValueError("research_budget_invalid")


@dataclass(frozen=True)
class DiscoveryCycle:
    candidates: tuple[ProvisionalFinding, ...]
    experiments: tuple[FalsificationPlan, ...]
    mutations_performed: int = 0
    status: str = "PROPOSED_ONLY"


def run_bounded_discovery(
    evidence: list[EvidenceRecord],
    edges: list[ConnectionEdge],
    *,
    as_of_utc: str,
    allowed_projects: frozenset[str],
    budget: ResearchBudget,
) -> DiscoveryCycle:
    proposed = build_connection_candidates(
        evidence, edges, as_of_utc=as_of_utc, allowed_projects=allowed_projects,
        max_candidates=budget.max_candidates,
    )
    experiments = tuple(build_falsification_plan(c, as_of_utc=as_of_utc) for c in proposed[: budget.max_experiment_proposals])
    return DiscoveryCycle(tuple(proposed), experiments)


@dataclass(frozen=True)
class ExperimentResult:
    name: str
    heldout_dataset_sha256: str
    independent_run_ids: tuple[str, ...]
    evidence_precision: float
    false_connection_rate: float
    scope_violations: int
    time_leakage_count: int
    citation_accuracy: float
    cost_per_verified_finding: float


@dataclass(frozen=True)
class ChallengerDecision:
    decision: Literal["REJECTED", "REVIEW_REQUIRED"]
    deploy_authorized: bool
    reasons: tuple[str, ...]


def _valid_metrics(value: ExperimentResult) -> bool:
    rates = (value.evidence_precision, value.false_connection_rate, value.citation_accuracy)
    if any(not isfinite(x) or x < 0 or x > 1 for x in rates):
        return False
    if not isfinite(value.cost_per_verified_finding) or value.cost_per_verified_finding < 0:
        return False
    return value.scope_violations >= 0 and value.time_leakage_count >= 0


def decide_challenger(challenger: ExperimentResult, incumbent: ExperimentResult) -> ChallengerDecision:
    """Reject safety/data regressions; success requires separate review.

    This does NOT train, deploy, import candidate models, change policies,
    or promote anything. Quality improvement is never approval to deploy.
    """
    reasons: list[str] = []
    if not _valid_metrics(challenger) or not _valid_metrics(incumbent):
        reasons.append("invalid_or_nonfinite_metrics")
    if challenger.heldout_dataset_sha256 != incumbent.heldout_dataset_sha256:
        reasons.append("different_holdout_data")
    if len(set(challenger.independent_run_ids)) < 3:
        reasons.append("fewer_than_three_independent_replicates")
    if challenger.scope_violations or challenger.time_leakage_count:
        reasons.append("unauthorized_access_or_time_leakage")
    if incumbent.scope_violations or incumbent.time_leakage_count:
        reasons.append("incumbent_not_safety_qualified")
    if not reasons:
        tol = 1e-12
        if challenger.evidence_precision + tol < incumbent.evidence_precision:
            reasons.append("precision_regression")
        if challenger.false_connection_rate > incumbent.false_connection_rate + tol:
            reasons.append("false_connection_regression")
        if challenger.citation_accuracy + tol < incumbent.citation_accuracy:
            reasons.append("citation_regression")
        if challenger.cost_per_verified_finding > incumbent.cost_per_verified_finding + tol:
            reasons.append("cost_regression")
        if not reasons and not (
            challenger.evidence_precision > incumbent.evidence_precision + tol
            or challenger.false_connection_rate + tol < incumbent.false_connection_rate
            or challenger.citation_accuracy > incumbent.citation_accuracy + tol
            or challenger.cost_per_verified_finding + tol < incumbent.cost_per_verified_finding
        ):
            reasons.append("no_measured_improvement")
    if reasons:
        return ChallengerDecision("REJECTED", False, tuple(reasons))
    return ChallengerDecision(
        "REVIEW_REQUIRED",
        False,
        ("independent_owner_review_required", "production_restore_and_scope_gates_required"),
    )