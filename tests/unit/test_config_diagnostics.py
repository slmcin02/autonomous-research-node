from services.config import get_settings
from services.observability.langfuse_client import LangfuseClient
from services.storage.graphiti_client import GraphitiClient
from services.storage.mem0_client import Mem0Client


def test_config_plane_diagnostics_contains_all_planes(monkeypatch):
    monkeypatch.setenv("ARN_LANGFUSE_ENABLED", "false")
    diag = get_settings().plane_diagnostics()
    assert set(diag.keys()) == {"retrieval", "graph", "memory", "observability", "validate_real"}


def test_graph_backend_validation_rejects_invalid_value(monkeypatch):
    monkeypatch.setenv("ARN_GRAPH_BACKEND", "invalid")
    ok, msg = get_settings().validate_graph_backend_selection()
    assert not ok
    assert "ARN_GRAPH_BACKEND" in msg


def test_graph_forced_real_fails_early(monkeypatch):
    monkeypatch.setenv("ARN_GRAPH_BACKEND", "graphiti")
    monkeypatch.setenv("ARN_GRAPHITI_URL", "http://localhost:9")
    try:
        GraphitiClient("http://localhost:9")
        assert False, "expected startup failure"
    except RuntimeError as exc:
        assert "Requested real graph backend" in str(exc)


def test_mem0_strict_startup_raises(monkeypatch):
    monkeypatch.setenv("ARN_MEM0_ENABLED", "true")
    monkeypatch.setenv("ARN_MEM0_STRICT_STARTUP", "true")
    monkeypatch.delenv("ARN_MEM0_CONFIG_JSON", raising=False)
    try:
        Mem0Client("./missing/config.json")
        assert False, "expected startup failure"
    except RuntimeError as exc:
        assert "Requested real Mem0 startup failed" in str(exc)


def test_langfuse_missing_creds_is_explicit(monkeypatch):
    monkeypatch.setenv("ARN_LANGFUSE_ENABLED", "true")
    monkeypatch.delenv("LANGFUSE_PUBLIC_KEY", raising=False)
    monkeypatch.delenv("LANGFUSE_SECRET_KEY", raising=False)
    monkeypatch.delenv("LANGFUSE_HOST", raising=False)
    client = LangfuseClient()
    assert not client.enabled
    assert client.status == "disabled_missing_credentials"


def test_validate_real_expectations_respects_required_planes(monkeypatch):
    monkeypatch.setenv("ARN_VALIDATE_REAL_REQUIRE_RETRIEVAL", "true")
    monkeypatch.setenv("ARN_VALIDATE_REAL_REQUIRE_GRAPH", "true")
    monkeypatch.setenv("ARN_VALIDATE_REAL_REQUIRE_MEM0", "false")
    monkeypatch.setenv("ARN_VALIDATE_REAL_REQUIRE_LANGFUSE", "false")
    settings = get_settings()
    ok, msg = settings.validate_real_expectations({"retrieval": "real", "graph": "fallback"})
    assert not ok
    assert "graph" in msg

    ok2, _ = settings.validate_real_expectations({"retrieval": "real", "graph": "real"})
    assert ok2
