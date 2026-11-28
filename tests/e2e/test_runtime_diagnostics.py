from __future__ import annotations

from fastapi.testclient import TestClient

from services.api.main import app


def test_runtime_diagnostics_exposes_plane_fields(monkeypatch):
    token = "synthetic-local-test-token-not-a-real-secret"
    monkeypatch.setenv("ARN_API_TOKEN", token)
    client = TestClient(app)
    response = client.get("/diagnostics/runtime", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    payload = response.json()
    planes = payload["runtime"]["planes"]
    for plane in ("retrieval", "graph", "memory", "observability", "causal"):
        assert plane in planes
        assert "mode" in planes[plane]
        assert "backend" in planes[plane]
        assert "status" in planes[plane]
        assert "last_error" in planes[plane]
        assert "blocker" in planes[plane]
