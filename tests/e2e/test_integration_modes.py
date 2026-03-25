import pytest

from services.storage.graphiti_client import GraphitiClient


def test_graphiti_runtime_real_mode_when_adapter_initializes(monkeypatch):
    import services.storage.graphiti_client as graph_mod

    class _FakeGraphiti(graph_mod.GraphAdapter):
        mode = "real"
        backend = "graphiti"

        def add_edge(self, src, rel, dst, provenance):
            return None

        def search_related(self, entity):
            return []

    monkeypatch.setenv("ARN_GRAPH_BACKEND", "graphiti")
    monkeypatch.setenv("ARN_GRAPHITI_URL", "http://graphiti.local")
    monkeypatch.setattr(graph_mod, "GraphitiRuntimeAdapter", lambda *args, **kwargs: _FakeGraphiti())
    client = GraphitiClient("http://graphiti.local")
    assert client.mode == "real"


def test_graphiti_runtime_forced_mode_fails_fast_when_adapter_fails(monkeypatch):
    monkeypatch.setenv("ARN_GRAPH_BACKEND", "graphiti")
    monkeypatch.setenv("ARN_GRAPHITI_URL", "http://graphiti.local")
    with pytest.raises(RuntimeError):
        GraphitiClient("http://graphiti.local")


def test_graph_auto_mode_still_falls_back(monkeypatch):
    monkeypatch.setenv("ARN_GRAPH_BACKEND", "auto")
    monkeypatch.setenv("ARN_GRAPHITI_URL", "http://graphiti.local")
    client = GraphitiClient("http://graphiti.local")
    assert client.mode == "fallback"
