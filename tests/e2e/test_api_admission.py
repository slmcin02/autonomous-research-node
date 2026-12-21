"""HTTP authorization and command-dispatch admission regression checks."""

from fastapi.testclient import TestClient

from services.api.main import app
from services.api.routes import tools
from services.exec.action_schema import ActionRequest

TOKEN = "synthetic-local-test-token-not-a-real-secret"


def test_missing_api_configuration_fails_closed(monkeypatch):
    monkeypatch.delenv("ARN_API_TOKEN", raising=False)
    client = TestClient(app)
    assert client.get("/diagnostics/runtime").status_code == 503
    assert client.get("/health").json() == {"status": "ok"}


def test_http_routes_require_owner_bearer_token(monkeypatch):
    monkeypatch.setenv("ARN_API_TOKEN", TOKEN)
    client = TestClient(app)
    for url in ("/diagnostics/runtime", "/runs/run_0123456789ab", "/claims/example"):
        assert client.get(url).status_code == 401
        assert client.get(url, headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert client.post("/ingest/documents", json={}).status_code == 401
    assert client.post("/runs", json={}).status_code == 401
    assert client.get("/diagnostics/runtime", headers={"Authorization": f"Bearer {TOKEN}"}).status_code == 200


def test_untrusted_tool_command_never_dispatched(monkeypatch):
    calls = []
    monkeypatch.setattr(tools, "run_bounded", lambda command: calls.append(command) or {}, raising=False)
    result = tools.execute_tool(ActionRequest(action_type="research", command="echo synthetic_canary"))
    assert result["status"] == "blocked"
    assert calls == []


def test_authenticated_tool_request_still_cannot_execute_shell(monkeypatch):
    monkeypatch.setenv("ARN_API_TOKEN", TOKEN)
    calls = []
    monkeypatch.setattr(tools, "run_bounded", lambda command: calls.append(command) or {}, raising=False)
    response = TestClient(app).post(
        "/tools/execute", headers={"Authorization": f"Bearer {TOKEN}"},
        json={"action_type": "research", "command": "echo synthetic_canary"},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "blocked"
    assert not calls

