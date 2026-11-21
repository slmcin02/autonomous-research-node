"""Adversarial provenance and project isolation regressions: synthetic data only."""

from dataclasses import replace

from services.orchestrator.connection_discovery import (
    ConnectionEdge,
    EvidenceRecord,
    assess_claim,
    build_connection_candidates,
)

NOW = "2026-11-20T20:00:00Z"
SCOPE = frozenset({"EARTH"})


def sample(**overrides: object) -> EvidenceRecord:
    fields = dict(
        evidence_id="e1", project_id="EARTH", source_uri="https://example.org/study",
        source_family_id="original-study", primary_source_id="primary-study",
        published_utc="2026-11-01T00:00:00Z", captured_utc="2026-11-02T00:00:00Z",
        source_span_id="span-1", stance="SUPPORT", independently_adjudicated=True,
    )
    fields.update(overrides)
    return EvidenceRecord(**fields)


def edge(**overrides: object) -> ConnectionEdge:
    fields = dict(
        edge_id="l1", project_id="EARTH", subject_id="site-A",
        object_id="star-B", predicate="MENTIONS", evidence_ids=("e1",),
        created_utc=NOW,
    )
    fields.update(overrides)
    return ConnectionEdge(**fields)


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


def test_independent_relation_types_are_not_silently_collapsed() -> None:
    relationships = [
        edge(edge_id="a", predicate="MENTIONS"),
        edge(
            edge_id="b", subject_id="star-B", object_id="site-C",
            predicate="GEOGRAPHICALLY_NEAR",
        ),
        edge(edge_id="c", predicate="POSSIBLY_SAME_ENTITY"),
        edge(
            edge_id="d", subject_id="star-B", object_id="site-C",
            predicate="SEMANTICALLY_SIMILAR",
        ),
    ]
    candidates = build_connection_candidates(
        [sample()], relationships, as_of_utc=NOW, allowed_projects=SCOPE,
    )
    same_endpoints = [
        candidate for candidate in candidates
        if (candidate.subject_id, candidate.object_id) == ("site-A", "site-C")
    ]
    assert len(same_endpoints) >= 2
    assert len({candidate.candidate_id for candidate in same_endpoints}) == len(same_endpoints)
    signatures = {candidate.relationship_types for candidate in same_endpoints}
    assert ("GEOGRAPHICALLY_NEAR", "MENTIONS") in signatures
    assert ("POSSIBLY_SAME_ENTITY", "SEMANTICALLY_SIMILAR") in signatures
