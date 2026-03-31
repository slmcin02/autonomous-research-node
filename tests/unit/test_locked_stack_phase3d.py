from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import services.stack_contract as stack_contract


class _Completed:
    def __init__(self, returncode: int, stdout: str = "", stderr: str = "") -> None:
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


def test_lean_probe_reason_transitions(monkeypatch) -> None:
    monkeypatch.setattr(
        "services.formal.lean_runner.verify_statement",
        lambda statement, out_dir: {"verified": False, "verification_mode": "scaffold_generated_only", "reason": "lean_binary_missing"},
    )
    payload = stack_contract._probe_lean_runtime(SimpleNamespace(artifacts_dir="artifacts"))
    assert payload["probe_details"]["reason"] == "lean_binary_missing"
    assert payload["current_status"] == "partial"

    monkeypatch.setattr(
        "services.formal.lean_runner.verify_statement",
        lambda statement, out_dir: {"verified": True, "verification_mode": "lean_runtime_verified", "reason": "verified"},
    )
    payload = stack_contract._probe_lean_runtime(SimpleNamespace(artifacts_dir="artifacts"))
    assert payload["probe_details"]["verification_mode"] == "lean_runtime_verified"
    assert payload["current_status"] == "healthy"


def test_qwen_contract_only_vs_runtime_verified(monkeypatch) -> None:
    monkeypatch.setattr(stack_contract, "_path_exists", lambda path: True)
    monkeypatch.setattr("services.stack_contract.shutil.which", lambda name: None)
    payload = stack_contract._probe_qwen_runtime()
    assert payload["probe_details"]["runtime_reason"] == "runtime_binary_missing"
    assert payload["current_status"] == "partial"

    monkeypatch.setattr("services.stack_contract.shutil.which", lambda name: "/usr/bin/ollama")

    calls: list[list[str]] = []

    def _fake_run(cmd, **kwargs):  # type: ignore[no-untyped-def]
        calls.append(cmd)
        if cmd[1] == "list":
            return _Completed(0, "NAME ID SIZE\nqwen3:8b abc 1GB\n")
        return _Completed(0, "runtime_ok")

    monkeypatch.setattr("services.stack_contract.subprocess.run", _fake_run)
    payload = stack_contract._probe_qwen_runtime()
    assert payload["probe_details"]["runtime_reason"] == "local_inference_verified"
    assert payload["current_status"] == "healthy"
    assert any(cmd[1] == "run" for cmd in calls)


def test_mcp_and_bounded_execution_honesty(monkeypatch) -> None:
    monkeypatch.setattr(
        "services.intake.mcp_server.mcp_capability_manifest",
        lambda: {"transport": "stdio", "capabilities": {"tools": [{"name": "x"}]}},
    )
    monkeypatch.setattr(
        "services.intake.mcp_server.mcp_tool_health_report",
        lambda: {
            "runtime_readiness": "command_present_only",
            "negotiation": {"initialize": "manifest_advertised_only", "full_mcp_runtime_verified": False},
            "disabled_state_clarity": True,
        },
    )
    mcp_payload = stack_contract._probe_mcp_runtime()
    assert mcp_payload["current_status"] == "partial"
    assert mcp_payload["probe_details"]["full_protocol_runtime_verified"] is False

    monkeypatch.setattr("services.exec.docker_runner.run_bounded", lambda command: {"returncode": 1})
    monkeypatch.setattr("services.exec.oi_bridge.run_open_interpreter_bounded", lambda task: {"status": "not_enabled"})
    monkeypatch.setattr(stack_contract, "_path_exists", lambda path: True)
    monkeypatch.setattr("services.stack_contract.shutil.which", lambda name: None)
    bounded_payload = stack_contract._probe_bounded_execution()
    assert bounded_payload["probe_details"]["reason"] == "docker_binary_missing"
    assert bounded_payload["current_status"] == "partial"


def test_doctor_and_quickstart_check_commands(tmp_path: Path) -> None:
    for cmd_name in ("doctor", "quickstart-check"):
        cmd = [sys.executable, "scripts/locked_stack.py", cmd_name, "--output-dir", str(tmp_path)]
        completed = subprocess.run(cmd, capture_output=True, text=True, check=False)
        assert completed.returncode == 0, completed.stderr
        payload = json.loads(completed.stdout)
        assert payload["command"] == cmd_name
        assert "counts" in payload
