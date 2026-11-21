"""Adversarial provenance and project isolation regressions: synthetic data only."""

from dataclasses import replace

from services.orchestrator.connection_discovery import (
    assess_claim,
    build_connection_candidates,
)
from tests.unit.test_connection_discovery_v1 import NOW, SCOPE, edge, sample


def test_same_primary_with_different_copy_family_is_one_origin() -> None:
    evidence = [
        sample(evidence_id="a", primary_source_id="p1", source_family_id="syndication-A"),
        sample(evidence_id="b", primary_source_id="p1", source_family_id="syndication-B"),
    ]
    result = assess_claim("claim", "EARTH", evidence, as_of_utc=NOW, allowed_projects=SCOPE)
    assert result.independent_support_families == 1


def test_same_origin_family_with_different_primary_labels_is_one_origin() -> None:
    evidence = [
        sample(evidence_id="a", primary_source_id="publication-A", source_family_id="origin-1"),
        sample(evidence_id="b", primary_source_id="publication-B", source_family_id="origin-1"),
    ]
    result = assess_claim("claim", "EARTH", evidence, as_of_utc=NOW, allowed_projects=SCOPE)
    assert result.independent_support_families == 1


def test_transitive_origin_aliases_cannot_inflate_corroboration() -> None:
    evidence = [
        sample(evidence_id="a", primary_source_id="p1", source_family_id="family-A"),
        sample(evidence_id="b", primary_source_id="p1", source_family_id="family-B"),
        sample(evidence_id="c", primary_source_id="p2", source_family_id="family-B"),
        sample(evidence_id="d", primary_source_id="p3", source_family_id="family-C"),
    ]
    result = assess_claim("claim", "EARTH", evidence, as_of_utc=NOW, allowed_projects=SCOPE)
    assert result.independent_support_families == 2
    assert result.truth_probability is None


def test_duplicate_evidence_identifier_with_conflicting_provenance_fails_closed() -> None:
    first = sample(evidence_id="same-id", primary_source_id="p1")
    tampered = replace(first, primary_source_id="p2")
    result = assess_claim("claim", "EARTH", [first, tampered], as_of_utc=NOW, allowed_projects=SCOPE)
    assert result.status == "BLOCKED_EVIDENCE"
    assert result.independent_support_families == 0


def test_edge_cannot_borrow_another_authorized_projects_source() -> None:
    foreign = sample(project_id="NOVA")
    edges = [
        edge(edge_id="l1"),
        edge(edge_id="l2", subject_id="star-B", object_id="site-C"),
    ]
    candidates = build_connection_candidates(
        [foreign], edges, as_of_utc=NOW, allowed_projects=frozenset({"EARTH", "NOVA"}),
    )
    assert candidates == []


def test_unknown_graph_predicate_fails_closed() -> None:
    # Data can arrive from JSON; Literal annotations do not enforce runtime validity.
    edges = [
        edge(edge_id="l1", predicate="UNVERIFIED_CAUSAL_PROOF"),
        edge(edge_id="l2", subject_id="star-B", object_id="site-C"),
    ]
    assert build_connection_candidates([sample()], edges, as_of_utc=NOW, allowed_projects=SCOPE) == []
