from __future__ import annotations

import pytest

from services.storage.graphiti_client import GraphitiClient


def test_graphiti_strict_contract_failure_is_explicit(monkeypatch):
    import services.storage.graphiti_client as graph_mod

    class _Resp:
        def __init__(self, code=200, body=None):
            self.status_code = code
            self._body = body if body is not None else {}

        def raise_for_status(self):
            if self.status_code >= 400:
                raise RuntimeError("http fail")

        def json(self):
            return self._body

    class _Client:
        def __init__(self, *args, **kwargs):
            pass

        def get(self, endpoint):
            return _Resp(200, {})

        def post(self, endpoint, json):
            return _Resp(200, {"results": "bad"})

    monkeypatch.setenv("ARN_GRAPH_BACKEND", "graphiti")
    monkeypatch.setenv("ARN_GRAPHITI_URL", "http://graphiti.local")
    monkeypatch.setenv("ARN_GRAPHITI_STRICT_CONTRACT", "true")
    monkeypatch.setattr(graph_mod.httpx, "Client", _Client)

    with pytest.raises(RuntimeError):
        GraphitiClient("http://graphiti.local")


def test_graphiti_strict_contract_success(monkeypatch):
    import services.storage.graphiti_client as graph_mod

    class _Resp:
        def __init__(self, code=200, body=None):
            self.status_code = code
            self._body = body if body is not None else {}

        def raise_for_status(self):
            if self.status_code >= 400:
                raise RuntimeError("http fail")

        def json(self):
            return self._body

    class _Client:
        def __init__(self, *args, **kwargs):
            pass

        def get(self, endpoint):
            return _Resp(200, {})

        def post(self, endpoint, json):
            return _Resp(200, {"results": []})

    monkeypatch.setenv("ARN_GRAPH_BACKEND", "graphiti")
    monkeypatch.setenv("ARN_GRAPHITI_URL", "http://graphiti.local")
    monkeypatch.setenv("ARN_GRAPHITI_STRICT_CONTRACT", "true")
    monkeypatch.setattr(graph_mod.httpx, "Client", _Client)

    client = GraphitiClient("http://graphiti.local")
    assert client.mode == "real"
    assert client.backend == "graphiti"
