from __future__ import annotations

import json

from scripts import runtime_stack


def test_boot_mixed_runs_compose_then_validation(monkeypatch):
    calls: list[list[str]] = []

    def _fake_run(cmd, cwd=None, env=None):
        calls.append(cmd)

        class _P:
            returncode = 0

        return _P()

    monkeypatch.setattr(runtime_stack.subprocess, "run", _fake_run)
    monkeypatch.setattr(runtime_stack, "_mode_env", lambda mode: {"ARN_GRAPH_BACKEND": "auto"})
    monkeypatch.setattr(runtime_stack, "_wait_for_health", lambda *_args, **_kwargs: True)
    rc = runtime_stack.cmd_boot("mixed", detach=True)
    assert rc == 0
    assert calls[0][:4] == ["docker", "compose", "--profile", "mixed"]
    assert "up" in calls[0]
    assert calls[1][-2:] == ["--expect", "any"]


def test_boot_times_out_when_health_does_not_come_up(monkeypatch):
    monkeypatch.setattr(runtime_stack, "_compose", lambda *_args, **_kwargs: 0)
    monkeypatch.setattr(runtime_stack, "_mode_env", lambda mode: {"ARN_API_BASE_URL": "http://localhost:8000"})
    monkeypatch.setattr(runtime_stack, "_wait_for_health", lambda *_args, **_kwargs: False)
    rc = runtime_stack.cmd_boot("fallback")
    assert rc == 1


def test_smoke_real_uses_real_expectation(monkeypatch):
    calls: list[list[str]] = []

    def _fake_run(cmd, cwd=None, env=None):
        calls.append(cmd)

        class _P:
            returncode = 0

        return _P()

    monkeypatch.setattr(runtime_stack.subprocess, "run", _fake_run)
    monkeypatch.setattr(runtime_stack, "_mode_env", lambda mode: {"ARN_GRAPH_BACKEND": "falkor"})
    rc = runtime_stack.cmd_smoke("real")
    assert rc == 0
    assert calls[0][-1] == "real"
    assert calls[1][-1] == "scripts/smoke_test.py"
    assert calls[2][-2:] == ["--mode", "real"]


def test_boot_fails_when_env_profile_missing(monkeypatch):
    monkeypatch.setattr(runtime_stack.Path, "exists", lambda self: False)
    rc = runtime_stack.cmd_boot("fallback")
    assert rc == 2


def test_diagnostics_uses_mode_expectation(monkeypatch):
    calls: list[list[str]] = []

    def _fake_run(cmd, cwd=None, env=None):
        calls.append(cmd)

        class _P:
            returncode = 0

        return _P()

    monkeypatch.setattr(runtime_stack.subprocess, "run", _fake_run)
    monkeypatch.setattr(runtime_stack, "_mode_env", lambda mode: {"ARN_LANGFUSE_ENABLED": "false"})
    rc = runtime_stack.cmd_diagnostics("fallback")
    assert rc == 0
    assert calls[0][-1] == "fallback"


def test_inspect_json_includes_summary(monkeypatch, capsys):
    payload = {
        "runtime": {
            "planes": {
                "retrieval": {"mode": "real", "status": "ok_real", "blocker": None},
                "graph": {"mode": "fallback", "status": "ok_fallback", "blocker": None},
                "memory": {"mode": "error", "status": "startup_error", "blocker": "bad cfg"},
            }
        }
    }
    monkeypatch.setattr(runtime_stack, "_mode_env", lambda mode: {"ARN_API_BASE_URL": "http://localhost:8000"})
    monkeypatch.setattr(runtime_stack, "_fetch_runtime_diagnostics", lambda *_args, **_kwargs: payload)

    rc = runtime_stack.cmd_inspect("fallback", json_only=True)
    out = capsys.readouterr().out
    assert rc == 0
    data = json.loads(out)
    assert data["summary"]["real_now"] == ["retrieval"]
    assert data["summary"]["fallback_now"] == ["graph"]
    assert data["summary"]["misconfigured_now"] == ["memory"]
