from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


def test_machine_ready_command_outputs_required_sections(tmp_path: Path) -> None:
    completed = subprocess.run(
        [sys.executable, "scripts/locked_stack.py", "machine-ready", "--output-dir", str(tmp_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode in {0, 1}
    payload = json.loads(completed.stdout)
    assert payload["command"] == "machine-ready"
    assert payload["operator_flow"][0] == "make start-here"
    assert payload["operator_flow"][4] == "make machine-ready"
    assert set(payload["lane_status"]) == {"lean4", "qwen3_8b", "docker_open_interpreter"}
    assert set(payload["status_glossary"]) == {"missing", "installed_unverified", "verified"}
    for lane in payload["lane_status"].values():
        assert lane["status"] in {"missing", "installed_unverified", "verified"}
        assert "remediation_command" in lane
    assert payload["mcp_classification"] == {
        "required_status": "advanced_optional",
        "runtime_gate_classification": "advanced_non_blocking",
        "blocks_core_readiness": False,
    }
    assert payload["python_runtime_policy"]["primary_supported_runtime"] == "3.13.x"
    assert payload["python_runtime_policy"]["audit_lane_runtime"] == "3.14.x"


def test_install_systemd_helpers_is_dry_run_by_default() -> None:
    completed = subprocess.run(
        [sys.executable, "scripts/install_systemd_helpers.py"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    payload = json.loads(completed.stdout)
    assert payload["command"] == "install-systemd-helpers"
    assert payload["mode"] == "dry_run"
    assert payload["optional"] is True
    assert "executed_commands" not in payload
    assert any("arn-runtime-health.timer" in cmd for cmd in payload["commands"])


def test_systemd_helper_units_and_runbook_present() -> None:
    for path in (
        "ops/systemd/arn-ollama-ensure.service",
        "ops/systemd/arn-docker-ensure.service",
        "ops/systemd/arn-runtime-health.service",
        "ops/systemd/arn-runtime-health.timer",
        "docs/MACHINE_READY_RUNBOOK.md",
    ):
        assert Path(path).exists(), path

    runbook = Path("docs/MACHINE_READY_RUNBOOK.md").read_text(encoding="utf-8")
    assert "make machine-ready" in runbook
    assert "MCP remains an advanced, non-blocking interoperability lane" in runbook
    assert "Python 3.14 remains an **audit/experimental lane**" in runbook


def test_makefile_contains_new_targets() -> None:
    makefile = Path("Makefile").read_text(encoding="utf-8")
    assert "machine-ready:" in makefile
    assert "python scripts/locked_stack.py machine-ready" in makefile
    assert "install-systemd-helpers:" in makefile
    assert "python scripts/install_systemd_helpers.py" in makefile
