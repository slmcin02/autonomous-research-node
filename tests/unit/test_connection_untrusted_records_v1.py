"""Malformed external records must not crash a bounded discovery cycle."""
from services.orchestrator.connection_discovery import (
    ConnectionEdge,
    EvidenceRecord,
    assess_claim,
    build_connection_candidates,
)

NOW = "2026-11-20T20:00:00Z"
SCOPE = frozenset({"EARTH"})


def sample(**kw):
    d = dict(
        evidence_id="a", project_id="EARTH", source_uri="https://example.org/a",
        source_family_id="original-a", primary_source_id="origin-a",
        published_utc="2026-11-02T00:00:00Z",
        captured_utc="2026-11-03T00:00:00Z", source_span_id="span",
        stance="SUPPORT", independently_adjudicated=True,
    )
    d.update(kw)
    return EvidenceRecord(**d)


def edge(**kw):
    d = dict(
        edge_id="edge1", project_id="EARTH",
        subject_id="site-A", object_id="star-B",
        predicate="MENTIONS", evidence_ids=("a",),
        created_utc="2026-11-03T00:00:00Z",
    )
    d.update(kw)
    return ConnectionEdge(**d)


def test_bad_timestamp_is_quarantined_not_exception():
    item = sample(captured_utc="not-a-valid-time")
    result = assess_claim("claim", "EARTH", [item], as_of_utc=NOW, allowed_projects=SCOPE)
    assert result.independent_support_families == 0
    assert result.unverified_items == 1


def test_publication_after_capture_not_independent_evidence():
    item = sample(captured_utc="2026-11-01T00:00:00Z")
    result = assess_claim("claim", "EARTH", [item], as_of_utc=NOW, allowed_projects=SCOPE)
    assert result.independent_support_families == 0
    assert result.unverified_items == 1


def test_bad_edge_time_is_rejected_without_crashing():
    edges = [edge(created_utc="bad-date"), edge(edge_id="edge2", subject_id="star-B", object_id="site-C")]
    result = build_connection_candidates([sample()], edges, as_of_utc=NOW, allowed_projects=SCOPE)
    assert result == []


def test_conflicting_duplicate_edge_identifiers_fail_closed():
    edges = [
        edge(edge_id="same", object_id="star-B"),
        edge(edge_id="same", subject_id="star-B", object_id="site-C"),
    ]
    result = build_connection_candidates([sample()], edges, as_of_utc=NOW, allowed_projects=SCOPE)
    assert result == []
