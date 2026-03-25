from __future__ import annotations

import json

from scripts import validate_integrations


def test_validate_integrations_any_reports_causal_and_observability(monkeypatch, capsys):
    monkeypatch.setenv("ARN_USE_REAL_EMBEDDINGS", "false")
    monkeypatch.setenv("ARN_USE_REAL_RERANK", "false")
    monkeypatch.setenv("ARN_GRAPH_BACKEND", "auto")
    monkeypatch.setenv("ARN_GRAPH_PATH", "./data/graph/fallback")
    monkeypatch.setenv("ARN_MEM0_ENABLED", "false")
    monkeypatch.setenv("ARN_LANGFUSE_ENABLED", "false")
    monkeypatch.setattr("sys.argv", ["validate_integrations.py", "--expect", "any"])

    rc = validate_integrations.main()
    out = capsys.readouterr().out
    payload = json.loads(out)
    assert rc == 0
    assert payload["modes"]["causal"] in {"real", "fallback"}
    assert payload["modes"]["observability"] == "fallback"
    assert payload["checks"]["causal_diagnostics"]["ok"] is True


def test_validate_integrations_real_applies_requirement_flags(monkeypatch):
    monkeypatch.setenv("ARN_USE_REAL_EMBEDDINGS", "false")
    monkeypatch.setenv("ARN_USE_REAL_RERANK", "false")
    monkeypatch.setenv("ARN_GRAPH_BACKEND", "auto")
    monkeypatch.setenv("ARN_MEM0_ENABLED", "false")
    monkeypatch.setenv("ARN_LANGFUSE_ENABLED", "false")
    monkeypatch.setenv("ARN_VALIDATE_REAL_REQUIRE_RETRIEVAL", "true")
    monkeypatch.setenv("ARN_VALIDATE_REAL_REQUIRE_GRAPH", "false")
    monkeypatch.setenv("ARN_VALIDATE_REAL_REQUIRE_MEM0", "false")
    monkeypatch.setenv("ARN_VALIDATE_REAL_REQUIRE_LANGFUSE", "false")
    monkeypatch.setattr("sys.argv", ["validate_integrations.py", "--expect", "real"])

    rc = validate_integrations.main()
    assert rc == 1
