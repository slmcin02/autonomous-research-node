"""Regression tests for Arrow fixed-size vector search and safe schema upgrades.

All fixtures use pytest tmp_path; no real persisted Research Node dataset is changed.
"""
from __future__ import annotations

import pytest

from services.storage.lancedb_store import LanceDBStore


def test_new_lancedb_table_uses_fixed_vector_and_searches(tmp_path, monkeypatch):
    pytest.importorskip("lancedb")
    pa = pytest.importorskip("pyarrow")
    monkeypatch.setenv("ARN_USE_REAL_EMBEDDINGS", "false")
    monkeypatch.setenv("ARN_USE_REAL_RERANK", "false")
    store = LanceDBStore(str(tmp_path / "lance"))
    assert store.mode == "real", store.last_error
    vector_type = store.adapter.table.schema.field("vector").type
    assert pa.types.is_fixed_size_list(vector_type)
    assert vector_type.list_size == 64
    store.ingest_chunks("d1", "Document", ["causal effect treatment", "unrelated"], {})
    results = store.query("causal effect", limit=2)
    assert results
    assert any(packet.text == "causal effect treatment" for packet in results)


def test_preexisting_variable_length_vector_schema_fails_closed_without_rewrite(tmp_path, monkeypatch):
    lancedb = pytest.importorskip("lancedb")
    pa = pytest.importorskip("pyarrow")
    monkeypatch.setenv("ARN_USE_REAL_EMBEDDINGS", "false")
    root = tmp_path / "legacy"
    db = lancedb.connect(str(root))
    old_schema = pa.schema([
        pa.field("id", pa.string()),
        pa.field("vector", pa.list_(pa.float32())),
    ])
    table = db.create_table("documents", schema=old_schema)
    table.add([{"id": "old-data", "vector": [0.1] * 64}])
    with pytest.raises(ValueError, match="incompatible.*vector.*schema"):
        LanceDBStore(str(root))
    table_after = db.open_table("documents")
    assert pa.types.is_list(table_after.schema.field("vector").type)
    assert table_after.count_rows() == 1


def test_incompatible_fixed_vector_dimension_refuses_unsafe_reuse(tmp_path, monkeypatch):
    lancedb = pytest.importorskip("lancedb")
    pa = pytest.importorskip("pyarrow")
    monkeypatch.setenv("ARN_USE_REAL_EMBEDDINGS", "false")
    root = tmp_path / "wrong_dim"
    db = lancedb.connect(str(root))
    schema = pa.schema([
        pa.field("id", pa.string()),
        pa.field("vector", pa.list_(pa.float32(), list_size=32)),
    ])
    table = db.create_table("documents", schema=schema)
    table.add([{"id": "other-model", "vector": [0.1] * 32}])
    with pytest.raises(ValueError, match="incompatible.*vector.*schema"):
        LanceDBStore(str(root))
    assert db.open_table("documents").count_rows() == 1
