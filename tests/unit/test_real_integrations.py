from pathlib import Path

from services.causal.dowhy_runner import estimate_effect
from services.causal.econml_runner import estimate_heterogeneous_effect
from services.storage.duck import DuckDBClient
from services.storage.graphiti_client import GraphitiClient
from services.storage.lancedb_store import LanceDBStore
from services.storage.mem0_client import Mem0Client


def test_duckdb_writes_metrics(tmp_path: Path):
    client = DuckDBClient(str(tmp_path / "analytics.duckdb"))
    client.write_metric("run-1", "score", 0.42)
    rows = client.fetch_metrics("run-1")
    assert rows and rows[0]["metric"] == "score"


def test_lancedb_ingest_and_hybrid_query(tmp_path: Path):
    store = LanceDBStore(str(tmp_path / "lance"))
    store.ingest_chunks("d1", "Doc", ["treatment has a causal effect", "unrelated sentence"], {"domain": "test"})
    hits = store.query("causal effect", limit=1)
    assert hits
    assert "causal" in hits[0].text.lower()


def test_graphiti_client_tracks_edges_without_json_file(tmp_path: Path):
    client = GraphitiClient(str(tmp_path / "not_a_json_path_anymore"))
    client.add_edge("a", "related_to", "b", "unit-test")
    related = client.search_related("a")
    assert related and related[0]["dst"] == "b"


def test_mem0_scoped_memory_roundtrip():
    client = Mem0Client("./config/mem0.json")
    client.remember("project-x", "Note 1")
    recalled = client.recall("project-x")
    assert "Note 1" in recalled["notes"]


def test_causal_lane_returns_realistic_structures():
    ate = estimate_effect("treatment", "outcome")
    hte = estimate_heterogeneous_effect()
    assert "estimate" in ate
    assert "ate" in hte
