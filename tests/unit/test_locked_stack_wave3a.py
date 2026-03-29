from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from services.intake.mcp_server import mcp_capability_manifest, mcp_tool_health_report
from services.stack_contract import build_component_health_matrix, build_cost_governance_report, build_stack_contract_report


def test_stack_contract_has_locked_components() -> None:
    report = build_stack_contract_report()
    assert len(report) >= 15
    required = {"component_name", "layer", "required_status", "free_first_status", "fallback_behavior"}
    assert required.issubset(report[0])


def test_component_health_matrix_shape_and_honesty() -> None:
    matrix = build_component_health_matrix()
    assert matrix
    by_name = {row["component_name"]: row for row in matrix}
    assert by_name["Leanstral proof assistant"]["current_status"] == "optional_missing"
    assert by_name["ShinkaEvolve"]["current_status"] in {"benchmark_only", "healthy"}


def test_cost_governance_free_first_defaults() -> None:
    rows = build_cost_governance_report()
    by_name = {row["component_name"]: row for row in rows}
    assert by_name["Qwen3.5-9B branch"]["default_enabled"] is False
    assert by_name["Qwen3.5-9B branch"]["cost_class"] == "optional_paid"


def test_mcp_manifest_and_health() -> None:
    manifest = mcp_capability_manifest()
    assert manifest["transport"] == "stdio"
    assert manifest["local_only"] is True
    names = {row["name"] for row in manifest["capabilities"]["tools"]}
    assert "inspect_stack_contract" in names
    health = mcp_tool_health_report()
    assert health["disabled_state_clarity"] is True


def test_validate_locked_stack_command(tmp_path: Path) -> None:
    cmd = [sys.executable, "scripts/locked_stack.py", "validate-locked-stack", "--output-dir", str(tmp_path)]
    completed = subprocess.run(cmd, capture_output=True, text=True, check=False)
    assert completed.returncode == 0, completed.stderr
    payload = json.loads(completed.stdout)
    assert payload["ok"] is True
    assert (tmp_path / "stack_contract_report.json").exists()
