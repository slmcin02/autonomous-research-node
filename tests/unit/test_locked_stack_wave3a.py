from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from services.intake.mcp_server import mcp_capability_manifest, mcp_tool_health_report
from services.stack_contract import (
    STATUS_VOCABULARY,
    build_component_health_matrix,
    build_cost_governance_report,
    build_cost_governance_runtime_truth_report,
    build_free_mode_runtime_proof,
    build_stack_contract_report,
    run_component_probes,
)


def test_stack_contract_is_static_shape() -> None:
    report = build_stack_contract_report()
    assert len(report) >= 15
    required = {"component_name", "layer", "required_status", "free_first_status", "fallback_behavior"}
    assert required.issubset(report[0])
    by_name = {row["component_name"]: row for row in report}
    assert by_name["MCP tool interface layer"]["required_status"] == "advanced_optional"
    assert by_name["MCP tool interface layer"]["core_runtime_gate"] is False
    assert by_name["MCP tool interface layer"]["advanced_interoperability_lane"] is True


def test_component_health_no_file_exists_overclaim() -> None:
    matrix = build_component_health_matrix()
    assert matrix
    by_name = {row["component_name"]: row for row in matrix}
    assert by_name["LangGraph orchestrator"]["current_status"] == "config_only"
    assert by_name["DuckDB analytics plane"]["current_status"] == "config_only"
    assert by_name["Qwen3-8B baseline worker"]["current_status"] == "config_only"
    assert by_name["Qwen3.5-9B benchmark branch"]["current_status"] == "benchmark_only"
    assert by_name["Leanstral proof assistant"]["current_status"] == "optional_missing"


def test_runtime_probes_are_explicitly_separated() -> None:
    static_matrix = build_component_health_matrix()
    assert all(row["probe_executed"] is False for row in static_matrix)

    probes = run_component_probes()
    probed_matrix = build_component_health_matrix(probes)
    assert any(row["probe_executed"] for row in probed_matrix)


def test_cost_governance_free_first_defaults() -> None:
    rows = build_cost_governance_report()
    by_name = {row["component_name"]: row for row in rows}
    assert by_name["Qwen3.5-9B benchmark branch"]["default_enabled"] is False
    assert by_name["Qwen3.5-9B benchmark branch"]["paid_mode_default_enabled"] is False
    assert by_name["Leanstral proof assistant"]["default_enabled"] is False


def test_mcp_manifest_and_health_are_conservative() -> None:
    manifest = mcp_capability_manifest()
    assert manifest["transport"] == "stdio"
    assert manifest["runtime_readiness"] in {"manifest_only", "manifest_and_registration_verified"}

    health = mcp_tool_health_report()
    assert health["runtime_readiness"] in {
        "command_present_only",
        "manifest_and_registration_verified",
        "partially_runtime_verified",
    }
    assert health["negotiation"]["full_mcp_runtime_verified"] is False
    assert health["manifest_generation"] is True
    assert health["capability_advertisement"] is True


def test_status_vocabulary_is_restricted() -> None:
    rows = build_component_health_matrix()
    assert all(row["current_status"] in STATUS_VOCABULARY for row in rows)


def test_runtime_truth_cost_fields_exist() -> None:
    rows = build_cost_governance_runtime_truth_report(run_component_probes())
    by_name = {row["component_name"]: row for row in rows}
    assert "free_runtime_mode_verified" in by_name["Langfuse observability"]
    assert "runtime_verified_mode" in by_name["Semantic Scholar intake"]
    assert by_name["Qwen3.5-9B benchmark branch"]["optional_paid_path_default_enabled"] is False


def test_free_mode_runtime_proof_artifact_shape() -> None:
    probes = run_component_probes()
    matrix = build_component_health_matrix(probes)
    artifact = build_free_mode_runtime_proof(probes, matrix)
    assert artifact["assessment"] == "phase_3c_free_mode_runtime_proof"
    assert isinstance(artifact["summary"]["runtime_proven"], list)
    assert artifact["required_component_count"] >= artifact["required_runtime_proven_count"]


def test_validate_locked_stack_command(tmp_path: Path) -> None:
    cmd = [sys.executable, "scripts/locked_stack.py", "validate-locked-stack", "--output-dir", str(tmp_path)]
    completed = subprocess.run(cmd, capture_output=True, text=True, check=False)
    assert completed.returncode == 0, completed.stderr
    payload = json.loads(completed.stdout)
    assert payload["ok"] is True
    assert (tmp_path / "stack_contract_report.json").exists()


def test_validate_free_mode_runtime_command(tmp_path: Path) -> None:
    cmd = [sys.executable, "scripts/locked_stack.py", "validate-free-mode-runtime", "--output-dir", str(tmp_path)]
    completed = subprocess.run(cmd, capture_output=True, text=True, check=False)
    assert completed.returncode == 0, completed.stderr
    payload = json.loads(completed.stdout)
    assert payload["command"] == "validate-free-mode-runtime"
    assert (tmp_path / "free_mode_runtime_proof.json").exists()
