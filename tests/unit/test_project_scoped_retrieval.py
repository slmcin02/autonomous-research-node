"""Project labels constrain both vector and lexical retrieval before ranking."""

import pytest

from services.storage.lancedb_store import FallbackRetrievalAdapter, LanceDBRetrievalAdapter


@pytest.fixture(params=["fallback", "lancedb"])
def store(request, tmp_path, monkeypatch):
    monkeypatch.setenv("ARN_USE_REAL_EMBEDDINGS", "false")
    monkeypatch.setenv("ARN_USE_REAL_RERANK", "false")
    if request.param == "lancedb":
        pytest.importorskip("lancedb")
        return LanceDBRetrievalAdapter(str(tmp_path / "lance"))
    return FallbackRetrievalAdapter()


def test_project_scope_excludes_other_projects_and_unclassified_data(store):
    store.ingest_chunks("a", "A", ["cobalt drift research"], {"project_id": "A"})
    store.ingest_chunks("b", "B", ["cobalt drift research"], {"project_id": "B"})
    store.ingest_chunks("u", "U", ["cobalt drift research"], {})
    for scope, expected in [("A", {"a"}), ("B", {"b"}), (None, {"u"}), ("C", set())]:
        hits = store.query("cobalt drift research", limit=10, project_id=scope)
        assert {p.source_id for p in hits} == expected


def test_identical_source_and_chunk_across_projects_have_distinct_evidence_ids(store):
    a = store.ingest_chunks("same", "A", ["identical text"], {"project_id": "A"})
    b = store.ingest_chunks("same", "B", ["identical text"], {"project_id": "B"})
    assert a[0].evidence_id != b[0].evidence_id


def test_scope_prefilter_is_not_limited_by_foreign_top_hits(store):
    for i in range(25):
        store.ingest_chunks(f"foreign-{i}", "B", ["cobalt drift research"], {"project_id": "B"})
    store.ingest_chunks("target", "A", ["cobalt drift research"], {"project_id": "A"})
    assert {p.source_id for p in store.query("cobalt drift research", limit=1, project_id="A")} == {"target"}


def test_invalid_project_labels_cannot_change_query_predicate(store):
    with pytest.raises(ValueError, match="invalid_project_id"):
        store.query("text", project_id="A' OR 1=1 --")
    with pytest.raises(ValueError, match="invalid_project_id"):
        store.ingest_chunks("bad", "Bad", ["text"], {"project_id": ""})

