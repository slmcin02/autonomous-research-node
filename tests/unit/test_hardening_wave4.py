from __future__ import annotations

from pathlib import Path

import pytest

from services.causal import dowhy_runner, econml_runner
from services.orchestrator.graph import OrchestratorGraph
from services.orchestrator.state import RunState
from services.storage.graphiti_client import GraphitiRuntimeAdapter
from services.storage.mem0_client import Mem0Client


class _FakeResponse:
    def __init__(self, status_code=200, data=None):
        self.status_code = status_code
        self._data = data if data is not None else {}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError("http error")

    def json(self):
        return self._data


class _FakeHTTPClient:
    def __init__(self, *args, **kwargs):
        self.calls: list[tuple[str, str, dict | None]] = []
        self.search_payload = {"results": []}

    def get(self, endpoint):
        self.calls.append(("GET", endpoint, None))
        return _FakeResponse(status_code=200, data={"ok": True})

    def post(self, endpoint, json=None):
        self.calls.append(("POST", endpoint, json))
        if "search" in endpoint:
            return _FakeResponse(status_code=200, data=self.search_payload)
        return _FakeResponse(status_code=200, data={"ok": True})


def test_graphiti_runtime_uses_configured_endpoints(monkeypatch):
    monkeypatch.setattr("services.storage.graphiti_client.httpx.Client", _FakeHTTPClient)
    monkeypatch.setenv("ARN_GRAPHITI_HEALTH_ENDPOINT", "/healthz")
    monkeypatch.setenv("ARN_GRAPHITI_READY_ENDPOINT", "/readyz")
    monkeypatch.setenv("ARN_GRAPHITI_EDGES_ENDPOINT", "/v2/edges")
    monkeypatch.setenv("ARN_GRAPHITI_SEARCH_RELATED_ENDPOINT", "/v2/search/related")
    monkeypatch.setenv("ARN_GRAPHITI_STRICT_CONTRACT", "true")

    adapter = GraphitiRuntimeAdapter("http://graphiti.local", group_id="g1")
    adapter.add_edge("a", "supports", "b", "test")
    adapter.search_related("a")
    calls = adapter._client.calls

    assert ("GET", "/healthz", None) in calls
    expected_edges_call = (
        "POST",
        "/v2/edges",
        {"source": "a", "relation": "supports", "destination": "b", "provenance": "test", "group_id": "g1"},
    )
    assert expected_edges_call in calls
    assert ("POST", "/v2/search/related", {"entity": "a", "group_id": "g1"}) in calls


def test_mem0_strict_startup_requires_valid_config(monkeypatch):
    monkeypatch.setenv("ARN_MEM0_ENABLED", "true")
    monkeypatch.setenv("ARN_MEM0_STRICT_STARTUP", "true")
    monkeypatch.delenv("ARN_MEM0_CONFIG_JSON", raising=False)
    with pytest.raises(RuntimeError):
        Mem0Client("./missing/mem0.json")


def test_causal_fallback_outputs_include_diagnostics(monkeypatch):
    monkeypatch.setattr(dowhy_runner, "_run_dowhy", lambda **kwargs: None)
    monkeypatch.setattr(econml_runner, "_run_econml", lambda **kwargs: None)
    ate = dowhy_runner.estimate_effect("treatment", "outcome")
    hte = econml_runner.estimate_heterogeneous_effect()
    assert "diagnostics" in ate
    assert "diagnostics" in hte
    assert "cate_p10" in hte and "cate_p90" in hte


def test_orchestrator_traces_storage_and_tool_interactions(tmp_path: Path):
    class _Tracer:
        def __init__(self):
            self.events = []

        def start_run(self, run_id, payload):
            self.events.append(("start", run_id, payload))

        def end_run(self, payload):
            self.events.append(("end", payload))

        def trace(self, name, payload):
            self.events.append((name, payload))

        def trace_node_start(self, run_id, node_name, payload):
            self.events.append((f"node_start:{node_name}", payload))

        def trace_node_end(self, run_id, node_name, payload):
            self.events.append((f"node_end:{node_name}", payload))

    class _Retrieval:
        mode = "fallback"
        retrieval_modes = {"backend": "in_memory"}

        def query(self, query, limit=5, *, project_id=None):
            from services.orchestrator.state import EvidencePacket

            return [
                EvidencePacket(
                    evidence_id="ev1",
                    source_type="paper",
                    source_id="d1",
                    title="t",
                    locator={},
                    text="causal effect evidence",
                    score=1.0,
                    retrieval_mode="fallback",
                    timestamp_ingested="2026-01-01T00:00:00+00:00",
                    metadata={"project_id": project_id},
                )
            ]

    class _Duck:
        def write_metric(self, run_id, metric, value):
            return None

    class _Graph:
        mode = "fallback"
        backend = "in_memory"

        def add_edge(self, src, rel, dst, provenance):
            return None

        def search_related(self, entity):
            return []

    class _Mem0:
        mode = "fallback"

        def recall(self, scope):
            return {"notes": []}

        def remember(self, scope, note):
            return None

    tracer = _Tracer()
    graph = OrchestratorGraph(_Retrieval(), _Duck(), _Graph(), _Mem0(), tracer)
    state = RunState(run_id="r1", user_query="What effect does treatment cause?", project_id="p1")
    graph.run(state)
    event_names = [e[0] for e in tracer.events]
    assert "retrieval:query" in event_names
    assert "graph:add_edge" in event_names
    # Without validated observations the causal stage must abstain;
    # it must never report effects computed from demo-only synthetic data.
    assert "causal:blocked_missing_dataset" in event_names
    assert "duckdb:write_metrics" not in event_names
    assert "tool:run_bounded" in event_names
    assert "storage:archive_write" in event_names
