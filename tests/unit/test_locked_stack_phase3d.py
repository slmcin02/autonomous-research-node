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
        lambda statement, out_dir: {
            "verified": False,
            "binary_present": False,
            "toolchain_present": False,
            "verification_attempted": False,
            "verification_mode": "scaffold_generated_only",
            "verification_exit_code": None,
            "reason": "lean_binary_missing",
        },
    )
    payload = stack_contract._probe_lean_runtime(SimpleNamespace(artifacts_dir="artifacts"))
    assert payload["probe_details"]["reason"] == "lean_binary_missing"
    assert payload["probe_details"]["lane_state"] == "scaffold_generated_only"
    assert payload["probe_details"]["binary_present"] is False
    assert payload["probe_details"]["toolchain_present"] is False
    assert payload["probe_details"]["verification_attempted"] is False
    assert payload["probe_details"]["verification_exit_code"] is None
    assert "verification_mode" in payload["probe_details"]
    assert "Install Lean 4" in payload["probe_details"]["next_action"]
    assert payload["probe_details"]["remediation_command"]
    assert payload["current_status"] == "partial"

    monkeypatch.setattr(
        "services.formal.lean_runner.verify_statement",
        lambda statement, out_dir: {
            "verified": True,
            "binary_present": True,
            "toolchain_present": True,
            "verification_attempted": True,
            "verification_mode": "lean_runtime_verified",
            "verification_exit_code": 0,
            "reason": "verified",
        },
    )
    payload = stack_contract._probe_lean_runtime(SimpleNamespace(artifacts_dir="artifacts"))
    assert payload["probe_details"]["verification_mode"] == "lean_runtime_verified"
    assert payload["probe_details"]["lane_state"] == "lean_runtime_verified"
    assert payload["probe_details"]["binary_present"] is True
    assert payload["probe_details"]["toolchain_present"] is True
    assert payload["probe_details"]["verification_attempted"] is True
    assert payload["probe_details"]["verification_exit_code"] == 0
    assert payload["current_status"] == "healthy"


def test_qwen_contract_only_vs_runtime_verified(monkeypatch) -> None:
    monkeypatch.setattr(stack_contract, "_path_exists", lambda path: True)
    monkeypatch.setattr("services.stack_contract.shutil.which", lambda name: None)
    payload = stack_contract._probe_qwen_runtime()
    assert payload["probe_details"]["runtime_reason"] == "runtime_binary_missing"
    assert payload["probe_details"]["runtime_binary_present"] is False
    assert payload["probe_details"]["runtime_service_reachable"] is False
    assert payload["probe_details"]["selected_model_present"] is False
    assert payload["probe_details"]["selected_model_name"] == ""
    assert payload["probe_details"]["inference_verified"] is False
    assert payload["probe_details"]["inference_exit_code"] is None
    assert "Install Ollama" in payload["probe_details"]["next_action"]
    assert payload["probe_details"]["remediation_command"]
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
    assert payload["probe_details"]["runtime_binary_present"] is True
    assert payload["probe_details"]["inference_attempted"] is True
    assert payload["probe_details"]["inference_verified"] is True
    assert payload["probe_details"]["runtime_service_reachable"] is True
    assert payload["probe_details"]["selected_model_present"] is True
    assert payload["probe_details"]["selected_model_name"] == "qwen3:8b"
    assert payload["probe_details"]["inference_exit_code"] == 0
    assert "verified" in payload["probe_details"]["next_action"].lower()
    assert payload["probe_details"]["remediation_command"] == "None"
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
            "negotiation": {
                "initialize": "manifest_advertised_only",
                "full_mcp_runtime_verified": False,
                "initialize_attempted": False,
            },
            "disabled_state_clarity": True,
            "local_stdio_runtime_surface": {"all_commands_registered": True, "mcp_binary_present": False},
        },
    )
    mcp_payload = stack_contract._probe_mcp_runtime()
    assert mcp_payload["current_status"] == "partial"
    assert mcp_payload["probe_details"]["full_protocol_runtime_verified"] is False
    assert mcp_payload["probe_details"]["protocol_runtime_verified"] is False
    assert mcp_payload["probe_details"]["initialize_attempted"] is False
    assert mcp_payload["probe_details"]["reason"] in {"command_surface_only", "manifest_and_registration_verified"}
    assert "next_action" in mcp_payload["probe_details"]
    assert mcp_payload["probe_details"]["remediation_command"]

    monkeypatch.setattr("services.exec.docker_runner.run_bounded", lambda command: {"returncode": 1})
    monkeypatch.setattr("services.exec.oi_bridge.run_open_interpreter_bounded", lambda task: {"status": "not_enabled"})
    monkeypatch.setattr(stack_contract, "_path_exists", lambda path: True)
    monkeypatch.setattr("services.stack_contract.shutil.which", lambda name: None)
    bounded_payload = stack_contract._probe_bounded_execution()
    assert bounded_payload["probe_details"]["reason"] == "docker_binary_missing"
    assert bounded_payload["probe_details"]["docker_binary_present"] is False
    assert bounded_payload["probe_details"]["docker_reachable"] is False
    assert bounded_payload["probe_details"]["docker_daemon_reachable"] is False
    assert bounded_payload["probe_details"]["bounded_runtime_attempted"] is False
    assert bounded_payload["probe_details"]["bounded_runtime_exit_code"] is None
    assert bounded_payload["probe_details"]["open_interpreter_policy_verified"] is True
    assert "Install Docker" in bounded_payload["probe_details"]["next_action"]
    assert bounded_payload["probe_details"]["remediation_command"]
    assert bounded_payload["current_status"] == "partial"


def test_doctor_and_quickstart_check_commands(tmp_path: Path) -> None:
    for cmd_name in ("doctor", "quickstart-check", "start-here", "setup-check", "runtime-dashboard"):
        cmd = [sys.executable, "scripts/locked_stack.py", cmd_name, "--output-dir", str(tmp_path)]
        completed = subprocess.run(cmd, capture_output=True, text=True, check=False)
        assert completed.returncode == 0, completed.stderr
        payload = json.loads(completed.stdout)
        assert payload["command"] == cmd_name
        if cmd_name in {"doctor", "quickstart-check", "start-here", "setup-check"}:
            assert "counts" in payload
        if cmd_name in {"doctor", "quickstart-check", "start-here"}:
            assert "advanced_interoperability_readiness" in payload
        if cmd_name == "runtime-dashboard":
            assert "core_counts" in payload
            assert payload["bootstrap_command"] == "make bootstrap-core-runtime"
            assert payload["verify_command"] == "make verify-core-runtime"
            assert set(payload["status_glossary"]) == {"missing", "installed_unverified", "verified"}
            assert len(payload["core_lane_summaries"]) == 3


def test_runtime_dashboard_lane_summaries_and_mcp_classification(tmp_path: Path) -> None:
    completed = subprocess.run(
        [sys.executable, "scripts/locked_stack.py", "runtime-dashboard", "--output-dir", str(tmp_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    payload = json.loads(completed.stdout)
    summaries = {row["lane_key"]: row for row in payload["core_lane_summaries"]}
    assert set(summaries) == {"lean4", "qwen3_8b", "docker_open_interpreter"}
    for lane in summaries.values():
        assert "bootstrap_script" in lane
        assert "verify_script" in lane
        assert "next_action" in lane
        assert "remediation_command" in lane
    assert payload["mcp_classification"] == {
        "required_status": "advanced_optional",
        "runtime_gate_classification": "advanced_non_blocking",
        "blocks_core_readiness": False,
    }


def test_elite_and_real_runtime_commands(tmp_path: Path) -> None:
    for cmd_name in ("elite-check", "validate-real-runtime"):
        cmd = [sys.executable, "scripts/locked_stack.py", cmd_name, "--output-dir", str(tmp_path)]
        completed = subprocess.run(cmd, capture_output=True, text=True, check=False)
        assert completed.returncode == 0, completed.stderr
        payload = json.loads(completed.stdout)
        assert payload["command"] == cmd_name
    elite_payload = json.loads(
        subprocess.run(
            [sys.executable, "scripts/locked_stack.py", "elite-check", "--output-dir", str(tmp_path)],
            capture_output=True,
            text=True,
            check=False,
        ).stdout
    )
    assert "preflight" in elite_payload
    assert "lean4" in elite_payload["preflight"]
    assert "core_runtime_readiness" in elite_payload
    assert "advanced_interoperability_readiness" in elite_payload
    assert "mcp_role" in elite_payload
    real_payload = json.loads(
        subprocess.run(
            [sys.executable, "scripts/locked_stack.py", "validate-real-runtime", "--output-dir", str(tmp_path)],
            capture_output=True,
            text=True,
            check=False,
        ).stdout
    )
    assert "operator_summary" in real_payload
    assert "partial_lane_details" in real_payload["operator_summary"]
    assert "core_partial_lane_details" in real_payload["operator_summary"]
    assert "advanced_interoperability_readiness" in real_payload["operator_summary"]


def test_runtime_preflight_includes_phase3j_core_fields() -> None:
    report = stack_contract.build_runtime_preflight_report()
    lean = report["lean4"]
    assert "binary_present" in lean
    assert "toolchain_present" in lean
    assert "verification_attempted" in lean
    assert "verification_mode" in lean
    assert "verification_exit_code" in lean
    assert "readiness_level" in lean
    qwen = report["qwen3_8b"]
    assert "runtime_binary_present" in qwen
    assert "runtime_service_reachable" in qwen
    assert "selected_model_present" in qwen
    assert "selected_model_name" in qwen
    assert "inference_attempted" in qwen
    assert "inference_verified" in qwen
    assert "inference_exit_code" in qwen
    assert "readiness_level" in qwen
    bounded = report["docker_open_interpreter"]
    assert "docker_binary_present" in bounded
    assert "docker_reachable" in bounded
    assert "docker_daemon_reachable" in bounded
    assert "bounded_runtime_attempted" in bounded
    assert "bounded_runtime_verified" in bounded
    assert "bounded_runtime_exit_code" in bounded
    assert "readiness_level" in bounded
    assert "core_partial_bootstrap" in report


def test_clear_core_partials_command(tmp_path: Path) -> None:
    cmd = [sys.executable, "scripts/locked_stack.py", "clear-core-partials", "--output-dir", str(tmp_path)]
    completed = subprocess.run(cmd, capture_output=True, text=True, check=False)
    assert completed.returncode == 0, completed.stderr
    payload = json.loads(completed.stdout)
    assert payload["command"] == "clear-core-partials"
    bootstrap = payload["core_partial_bootstrap"]
    assert bootstrap["assessment"] == "phase_3k_core_partials_bootstrap"
    assert bootstrap["core_required_count"] == 3
    assert "core_runtime_proven_count" in bootstrap
    assert "core_partial_count" in bootstrap
    assert "core_blocked_count" in bootstrap
    lanes = {row["component_name"]: row for row in bootstrap["lanes"]}
    assert "Lean 4 formal verifier" in lanes
    assert "Qwen3-8B baseline worker" in lanes
    assert "Docker/Open Interpreter bounded execution" in lanes
    assert lanes["Lean 4 formal verifier"]["status"] in {"missing", "installed_but_unverified", "verified"}
    assert "remediation_command" in lanes["Qwen3-8B baseline worker"]
    assert lanes["Docker/Open Interpreter bounded execution"]["open_interpreter_policy_verified"] in {True, False}


def test_mcp_lane_remains_advanced_non_blocking() -> None:
    report = stack_contract.build_stack_contract_report()
    mcp_row = next(row for row in report if row["component_name"] == "MCP tool interface layer")
    assert mcp_row["required_status"] == "advanced_optional"
    assert mcp_row["runtime_gate_classification"] == "advanced_non_blocking"
    assert mcp_row["core_runtime_gate"] is False
    assert mcp_row["advanced_interoperability_lane"] is True


def test_bootstrap_scripts_are_dry_run_by_default() -> None:
    for script_name, lane in (
        ("bootstrap_lean4.py", "lean4"),
        ("bootstrap_qwen_ollama.py", "qwen3_8b"),
        ("bootstrap_docker_runtime.py", "docker_open_interpreter"),
    ):
        completed = subprocess.run(
            [sys.executable, f"scripts/{script_name}", "--json"],
            capture_output=True,
            text=True,
            check=False,
        )
        assert completed.returncode == 0, completed.stderr
        payload = json.loads(completed.stdout)
        assert payload["lane"] == lane
        assert payload["bootstrap_mode"] == "dry_run"
        assert payload["commands"]
        assert payload["executed_commands"] == []
        assert payload["status"] in {"missing", "installed_but_unreachable", "installed_but_unverified", "verified"}


def test_verify_scripts_return_code_matches_ok_flag() -> None:
    for script_name in ("verify_lean_runtime.py", "verify_qwen_runtime.py", "verify_docker_runtime.py"):
        completed = subprocess.run(
            [sys.executable, f"scripts/{script_name}", "--json"],
            capture_output=True,
            text=True,
            check=False,
        )
        payload = json.loads(completed.stdout)
        assert payload["status"] in {"verified", "failed"}
        assert (completed.returncode == 0) == bool(payload["ok"])


def test_bootstrap_and_verify_core_runtime_commands(tmp_path: Path) -> None:
    bootstrap = subprocess.run(
        [sys.executable, "scripts/locked_stack.py", "bootstrap-core-runtime", "--output-dir", str(tmp_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert bootstrap.returncode == 0, bootstrap.stderr
    bootstrap_payload = json.loads(bootstrap.stdout)
    assert bootstrap_payload["command"] == "bootstrap-core-runtime"
    assert "core_counts" in bootstrap_payload
    assert len(bootstrap_payload["core_lanes"]) == 3
    assert len(bootstrap_payload["core_lane_summaries"]) == 3
    assert any("bootstrap_script" in lane for lane in bootstrap_payload["core_lanes"])

    verify = subprocess.run(
        [sys.executable, "scripts/locked_stack.py", "verify-core-runtime", "--output-dir", str(tmp_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert verify.returncode in {0, 1}
    verify_payload = json.loads(verify.stdout)
    assert verify_payload["command"] == "verify-core-runtime"
    assert "core_counts" in verify_payload
    assert "core_lane_status" in verify_payload
    assert len(verify_payload["core_lane_summaries"]) == 3
    assert set(verify_payload["core_lane_status"]) == {"lean4", "qwen3_8b", "docker_open_interpreter"}


def test_runtime_runbook_references_canonical_commands() -> None:
    runbook = Path("docs/RUNTIME_BOOTSTRAP_RUNBOOK.md").read_text(encoding="utf-8")
    for command in (
        "make runtime-dashboard",
        "make bootstrap-core-runtime",
        "make verify-core-runtime",
        "python scripts/bootstrap_lean4.py --yes",
        "python scripts/bootstrap_qwen_ollama.py --yes",
        "python scripts/bootstrap_docker_runtime.py --yes",
        "python scripts/verify_lean_runtime.py --json",
        "python scripts/verify_qwen_runtime.py --json",
        "python scripts/verify_docker_runtime.py --json",
    ):
        assert command in runbook


def test_makefile_includes_runtime_dashboard_target() -> None:
    makefile = Path("Makefile").read_text(encoding="utf-8")
    assert "runtime-dashboard:" in makefile
    assert "python scripts/locked_stack.py runtime-dashboard" in makefile
