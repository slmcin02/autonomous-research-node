"""Legacy search packets are not independently corroborated source evidence."""

from services.orchestrator.connection_source_adapter import (
    ReviewReceipt,
    adapt_retrieval_package,
)

NOW = "2026-11-20T20:00:00Z"
SCOPE = frozenset({"EARTH"})


def packet(**item_overrides):
    row = {
        "evidence_id": "e1",
        "source": {"source_id": "source-1", "source_type": "doc"},
        "rank": 7,
        "ranking": {"score": 0.01},
        "snippet": "No causal relationship was assessed.",
    }
    row.update(item_overrides)
    return {"run_id": "run-1", "evidence": [row]}


def receipt(**kw):
    fields = dict(
        receipt_id="review-1", evidence_id="e1", project_id="EARTH",
        source_id="source-1", source_uri="https://example.org/source-1",
        source_family_id="primary-publication",
        primary_source_id="primary-1",
        published_utc="2026-11-01T00:00:00Z",
        captured_utc="2026-11-02T00:00:00Z",
        reviewed_utc="2026-11-03T00:00:00Z",
        source_span_id="span-1", stance="MENTION",
    )
    fields.update(kw)
    return ReviewReceipt(**fields)


def project(package=None, receipts=(), trusted=frozenset()):
    return adapt_retrieval_package(
        packet() if package is None else package,
        project_id="EARTH", as_of_utc=NOW, allowed_projects=SCOPE,
        review_receipts=receipts, trusted_receipt_ids=trusted,
    )


def test_legacy_retrieval_packet_without_review_is_quarantined():
    result = project()
    assert result.accepted == ()
    assert result.quarantined_count == 1
    assert result.status == "QUARANTINED_UNREVIEWED"


def test_trusted_review_projects_exact_stance_not_rank_or_negation():
    result = project(receipts=(receipt(),), trusted=frozenset({"review-1"}))
    assert len(result.accepted) == 1
    assert result.accepted[0].stance == "MENTION"
    assert result.accepted[0].retrieval_score == 0.01
    assert result.accepted[0].independently_adjudicated is True
    assert result.auto_deployed is False


def test_untrusted_review_receipt_does_not_approve_source():
    result = project(receipts=(receipt(),), trusted=frozenset())
    assert result.accepted == () and result.quarantined_count == 1


def test_review_source_identifier_mismatch_quarantined():
    result = project(receipts=(receipt(source_id="other"),), trusted=frozenset({"review-1"}))
    assert result.accepted == () and result.quarantined_count == 1


def test_future_or_capture_before_publication_reviews_quarantined():
    future = receipt(reviewed_utc="2026-12-01T00:00:00Z")
    invalid = receipt(captured_utc="2026-10-31T00:00:00Z")
    for row in (future, invalid):
        result = project(receipts=(row,), trusted=frozenset({"review-1"}))
        assert result.accepted == () and result.quarantined_count == 1


def test_foreign_project_blocked_without_revealing_evidence_ids():
    result = adapt_retrieval_package(
        packet(), project_id="NOVA", as_of_utc=NOW,
        allowed_projects=SCOPE, review_receipts=(receipt(),),
        trusted_receipt_ids=frozenset({"review-1"}),
    )
    assert result.status == "BLOCKED_SCOPE"
    assert result.accepted == ()
    assert result.quarantined_evidence_ids == ()