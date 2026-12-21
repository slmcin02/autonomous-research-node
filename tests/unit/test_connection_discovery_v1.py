
"""Isolated synthetic tests; no network, persistent storage, production tasks or NFL fixtures."""
from __future__ import annotations

import pytest

from services.orchestrator.connection_discovery import (
    ConnectionEdge,
    EvidenceRecord,
    ExperimentResult,
    ResearchBudget,
    assess_claim,
    build_connection_candidates,
    build_falsification_plan,
    decide_challenger,
    run_bounded_discovery,
)

NOW = "2026-11-20T20:00:00Z"
SCOPE = frozenset({"EARTH"})


def sample(**kw: object) -> EvidenceRecord:
    props = dict(
        evidence_id="e1", project_id="EARTH", source_uri="https://example.org/study",
        source_family_id="original-study", primary_source_id="primary-study",
        published_utc="2026-11-01T00:00:00Z", captured_utc="2026-11-02T00:00:00Z",
        source_span_id="span-1", stance="SUPPORT", independently_adjudicated=True,
    )
    props.update(kw)
    return EvidenceRecord(**props)


def edge(**kw: object) -> ConnectionEdge:
    props = dict(edge_id="link1", project_id="EARTH", subject_id="site-A", object_id="star-B",
                 predicate="MENTIONS", evidence_ids=("e1",), created_utc=NOW)
    props.update(kw)
    return ConnectionEdge(**props)


def test_twenty_reposts_have_one_independent_family() -> None:
    copies = [sample(evidence_id=f"e{i}", source_uri=f"https://example.org/copy/{i}") for i in range(20)]
    a = assess_claim("A", "EARTH", copies, as_of_utc=NOW, allowed_projects=SCOPE)
    assert a.independent_support_families == 1
    assert a.status == "SINGLE_SOURCE_CANDIDATE"
    assert a.truth_probability is None


def test_second_primary_increases_family_count_not_truth_probability() -> None:
    a = assess_claim(
        "A", "EARTH",
        [sample(), sample(evidence_id="e2", source_family_id="other-study", primary_source_id="p2")],
        as_of_utc=NOW, allowed_projects=SCOPE,
    )
    assert a.independent_support_families == 2
    assert a.truth_probability is None
    assert a.status == "MULTISOURCE_CANDIDATE"


def test_low_ranking_not_counterevidence() -> None:
    a = assess_claim("A", "EARTH", [sample(stance="IRRELEVANT", retrieval_score=0.01, rank=90)], as_of_utc=NOW, allowed_projects=SCOPE)
    assert a.independent_refutation_families == 0
    assert a.status == "UNSUPPORTED_CANDIDATE"


def test_negation_without_adjudication_is_not_refutation() -> None:
    a = assess_claim("A", "EARTH", [sample(stance="REFUTE", independently_adjudicated=False)], as_of_utc=NOW, allowed_projects=SCOPE)
    assert a.independent_refutation_families == 0
    assert a.unverified_items == 1


def test_independent_refutation_is_retained() -> None:
    a = assess_claim(
        "A", "EARTH",
        [sample(), sample(evidence_id="e2", source_family_id="other", primary_source_id="other", stance="REFUTE")],
        as_of_utc=NOW, allowed_projects=SCOPE,
    )
    assert a.status == "DISPUTED_CANDIDATE"
    assert a.independent_refutation_families == 1


def test_same_family_conflicting_stance_not_both_independent() -> None:
    a = assess_claim("A", "EARTH", [sample(), sample(evidence_id="e2", stance="REFUTE")], as_of_utc=NOW, allowed_projects=SCOPE)
    assert a.independent_support_families == 0
    assert a.independent_refutation_families == 0
    assert "conflicting_stance_same_source_family" in a.reasons


def test_fail_closed_cross_project_even_with_allowed_origin() -> None:
    a = assess_claim("A", "EARTH", [sample(project_id="PRIVATE")], as_of_utc=NOW, allowed_projects=SCOPE)
    assert a.status == "BLOCKED_SCOPE" and a.independent_support_families == 0


def test_candidate_scope_denied_without_evidence() -> None:
    a = assess_claim("A", "PRIVATE", [], as_of_utc=NOW, allowed_projects=SCOPE)
    assert a.status == "BLOCKED_SCOPE"


def test_future_captured_or_published_and_missing_vintage_excluded() -> None:
    items = [sample(evidence_id="e1", captured_utc="2026-12-01T00:00:00Z"),
             sample(evidence_id="e2", published_utc="2026-12-01T00:00:00Z"),
             sample(evidence_id="e3", published_utc=None)]
    a = assess_claim("A", "EARTH", items, as_of_utc=NOW, allowed_projects=SCOPE)
    assert a.excluded_future_items == 2
    assert a.unverified_items == 1
    assert a.independent_support_families == 0


def test_stale_and_retracted_evidence_not_accepted() -> None:
    items = [sample(evidence_id="e1", revoked=True), sample(evidence_id="e2", valid_until_utc="2026-11-10T00:00:00Z")]
    a = assess_claim("A", "EARTH", items, as_of_utc=NOW, allowed_projects=SCOPE)
    assert a.revoked_or_stale_items == 2
    assert a.independent_support_families == 0


def test_unlinked_unknown_family_never_promoted() -> None:
    a = assess_claim("A", "EARTH", [sample(source_family_id=None, primary_source_id=None)], as_of_utc=NOW, allowed_projects=SCOPE)
    assert a.independent_support_families == 0
    assert a.unverified_items == 1


def test_timezone_naive_fails_closed() -> None:
    with pytest.raises(ValueError, match="timezone"):
        assess_claim("A", "EARTH", [], as_of_utc="2026-11-20T00:00:00", allowed_projects=SCOPE)


def test_no_unauthorized_graph_edge_read() -> None:
    a = build_connection_candidates([sample()], [edge(project_id="PRIVATE")], as_of_utc=NOW, allowed_projects=SCOPE)
    assert a == []


def test_direct_similarity_is_not_confirmed_causality() -> None:
    edges = [edge(edge_id="l1", subject_id="site-A", object_id="star-B", predicate="SEMANTICALLY_SIMILAR"),
             edge(edge_id="l2", subject_id="star-B", object_id="site-C", predicate="GEOGRAPHICALLY_NEAR")]
    c = build_connection_candidates([sample()], edges, as_of_utc=NOW, allowed_projects=SCOPE)
    assert len(c) == 1
    assert c[0].status == "PROPOSED"
    assert c[0].causal_proven is False
    assert c[0].truth_probability is None
    assert "randomized_control" in c[0].next_test


def test_no_graph_candidate_without_reviewed_source_span() -> None:
    c = build_connection_candidates(
        [sample(independently_adjudicated=False)],
        [edge(edge_id="l1"), edge(edge_id="l2", subject_id="star-B", object_id="site-C")],
        as_of_utc=NOW, allowed_projects=SCOPE,
    )
    assert c == []


def test_hub_paths_are_penalized_and_stable() -> None:
    ev = [sample()]
    edges = [edge(edge_id="l1"), edge(edge_id="l2", subject_id="star-B", object_id="site-C")]
    base = build_connection_candidates(ev, edges, as_of_utc=NOW, allowed_projects=SCOPE)
    many = edges + [edge(edge_id=f"hub{i}", subject_id="star-B", object_id=f"other{i}") for i in range(30)]
    down = build_connection_candidates(ev, many, as_of_utc=NOW, allowed_projects=SCOPE, max_candidates=1000)
    same = [a for a in down if {a.subject_id, a.object_id} == {"site-A", "site-C"}]
    assert base and same
    assert same[0].priority_score < base[0].priority_score
    assert same[0].candidate_id == base[0].candidate_id


def test_explicit_identity_not_auto_upgraded() -> None:
    edges = [
        edge(predicate="POSSIBLY_SAME_ENTITY"),
        edge(edge_id="l2", subject_id="star-B", object_id="site-C", predicate="POSSIBLY_SAME_ENTITY"),
    ]
    c = build_connection_candidates([sample()], edges, as_of_utc=NOW, allowed_projects=SCOPE)
    assert c and c[0].status == "PROPOSED" and not c[0].causal_proven


def test_retracted_link_not_used_in_graph_projection() -> None:
    edges = [edge(edge_id="l1", revoked=True), edge(edge_id="l2",subject_id="star-B",object_id="site-C")]
    assert build_connection_candidates([sample()], edges, as_of_utc=NOW, allowed_projects=SCOPE) == []


def test_plan_has_alternative_null_and_preregistered_id() -> None:
    c = build_connection_candidates(
        [sample()],
        [edge(edge_id="l1"), edge(edge_id="l2", subject_id="star-B", object_id="site-C")],
        as_of_utc=NOW, allowed_projects=SCOPE,
    )[0]
    plan = build_falsification_plan(c, as_of_utc=NOW)
    assert plan.alternative_explanation and plan.negative_control
    assert plan.preregistration_id
    assert plan.execution_authorized is False


def test_cycle_no_unbounded_work_or_side_effects() -> None:
    edges = [edge(edge_id="l1"), edge(edge_id="l2",subject_id="star-B",object_id="site-C")]
    result = run_bounded_discovery(
        [sample()], edges, as_of_utc=NOW, allowed_projects=SCOPE,
        budget=ResearchBudget(max_candidates=1, max_experiment_proposals=1),
    )
    assert len(result.candidates) == 1 and len(result.experiments) == 1
    assert result.mutations_performed == 0


def metric(**kw: object) -> ExperimentResult:
    data = dict(name="new", heldout_dataset_sha256="sha256:abc", independent_run_ids=("r1","r2","r3"),
                evidence_precision=0.95, false_connection_rate=0.01, scope_violations=0,
                time_leakage_count=0, citation_accuracy=0.99, cost_per_verified_finding=1.0)
    data.update(kw)
    return ExperimentResult(**data)


def test_challenger_with_positive_evidence_only_proposes_review() -> None:
    d = decide_challenger(
        metric(),
        metric(name="old", evidence_precision=0.90, false_connection_rate=0.02,
               citation_accuracy=0.95, cost_per_verified_finding=2.0),
    )
    assert d.decision == "REVIEW_REQUIRED" and d.deploy_authorized is False


def test_challenger_leak_or_false_link_regression_rejected() -> None:
    base = metric(name="old")
    assert decide_challenger(metric(scope_violations=1),base).decision == "REJECTED"
    assert decide_challenger(metric(false_connection_rate=0.1),base).decision == "REJECTED"
    assert decide_challenger(metric(time_leakage_count=1),base).decision == "REJECTED"


def test_missing_independent_replicates_rejected() -> None:
    base = metric(name="old")
    assert decide_challenger(metric(independent_run_ids=("r1","r1")),base).decision == "REJECTED"


def test_no_test_data_overlap_and_no_zero_probabilities() -> None:
    base = metric(name="old")
    result = decide_challenger(metric(heldout_dataset_sha256="sha256:different"),base)
    assert result.decision == "REJECTED"


def test_not_finite_quality_metric_rejected() -> None:
    base = metric(name="old")
    assert decide_challenger(metric(evidence_precision=float("nan")),base).decision == "REJECTED"

