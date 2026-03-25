from pathlib import Path

from services.causal import dowhy_runner, econml_runner
from services.storage.duck import DuckDBClient
from services.storage.graphiti_client import FallbackGraphAdapter, GraphitiClient
from services.storage.lancedb_store import LanceDBStore
from services.storage.mem0_client import FallbackMemoryAdapter, Mem0Client


def test_duckdb_writes_metrics(tmp_path: Path):
    client = DuckDBClient(str(tmp_path / "analytics.duckdb"))
    client.write_metric("run-1", "score", 0.42)
    rows = client.fetch_metrics("run-1")
    assert rows and rows[0]["metric"] == "score"


def test_retrieval_mode_reports_real_or_fallback(tmp_path: Path):
    store = LanceDBStore(str(tmp_path / "lance"))
    store.ingest_chunks("d1", "Doc", ["treatment has a causal effect", "unrelated sentence"], {"domain": "test"})
    hits = store.query("causal effect", limit=1)
    assert hits
    assert store.mode in {"real", "fallback"}
    assert store.retrieval_modes["backend"] in {"lancedb", "in_memory"}


def test_graphiti_fallback_adapter_mode():
    client = GraphitiClient("./not-redis")
    assert isinstance(client.adapter, FallbackGraphAdapter)
    assert client.mode == "fallback"


def test_graphiti_real_mode_attempt_is_explicit():
    client = GraphitiClient("redis://localhost:6379/0")
    assert client.mode in {"real", "fallback"}


def test_mem0_fallback_mode(monkeypatch):
    monkeypatch.setenv("ARN_MEM0_ENABLED", "false")
    client = Mem0Client("./config/mem0.json")
    assert isinstance(client.adapter, FallbackMemoryAdapter)
    client.remember("project-x", "Note 1")
    recalled = client.recall("project-x")
    assert "Note 1" in recalled["notes"]


def test_mem0_real_mode_attempt_is_explicit(monkeypatch):
    monkeypatch.setenv("ARN_MEM0_ENABLED", "true")
    client = Mem0Client("./config/mem0.json")
    assert client.mode in {"real", "fallback"}


def test_causal_fallback_path_is_explicit(monkeypatch):
    monkeypatch.setattr(dowhy_runner, "_run_dowhy", lambda **kwargs: None)
    monkeypatch.setattr(econml_runner, "_run_econml", lambda **kwargs: None)
    ate = dowhy_runner.estimate_effect("treatment", "outcome")
    hte = econml_runner.estimate_heterogeneous_effect()
    assert ate["mode"] == "fallback"
    assert hte["mode"] == "fallback"


def test_causal_real_path_is_explicit(monkeypatch):
    monkeypatch.setattr(
        dowhy_runner,
        "_run_dowhy",
        lambda **kwargs: {
            "identified_estimand": "id",
            "estimate": 1.0,
            "estimator_name": "dowhy",
            "confidence_interval": [0.9, 1.1],
            "refutation_results": "ok",
        },
    )
    monkeypatch.setattr(
        econml_runner,
        "_run_econml",
        lambda **kwargs: {"model": "econml", "ate": 1.0, "cate_min": 0.5, "cate_max": 1.5},
    )
    ate = dowhy_runner.estimate_effect("treatment", "outcome")
    hte = econml_runner.estimate_heterogeneous_effect()
    assert ate["mode"] == "real"
    assert hte["mode"] == "real"


def test_retrieval_fallback_path_explicit(monkeypatch):
    import services.storage.lancedb_store as lstore

    monkeypatch.setattr(lstore, "LanceDBRetrievalAdapter", lambda base_path: (_ for _ in ()).throw(RuntimeError("no lancedb")))
    store = lstore.LanceDBStore("/tmp/any")
    assert store.mode == "fallback"


def test_retrieval_real_path_explicit(monkeypatch):
    import services.storage.lancedb_store as lstore

    class _FakeReal:
        mode = "real"

        @property
        def retrieval_modes(self):
            return {"backend": "lancedb"}

        def ingest_chunks(self, doc_id, title, chunks, metadata):
            return []

        def query(self, query, limit=5):
            return []

    monkeypatch.setattr(lstore, "LanceDBRetrievalAdapter", lambda base_path: _FakeReal())
    store = lstore.LanceDBStore("/tmp/any")
    assert store.mode == "real"
