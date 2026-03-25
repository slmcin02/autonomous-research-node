from __future__ import annotations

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
    rc = runtime_stack.cmd_boot("mixed", detach=True)
    assert rc == 0
    assert calls[0][:4] == ["docker", "compose", "--profile", "mixed"]
    assert "up" in calls[0]
    assert calls[1][-2:] == ["--expect", "any"]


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
