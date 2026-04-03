from __future__ import annotations

from services.stack_contract import LOCKED_COMPONENTS, build_component_health_matrix, build_free_mode_runtime_proof


def test_free_mode_runtime_proof_classifies_partial_honestly() -> None:
    probes = {
        "Lean 4 formal verifier": {
            "probe_executed": True,
            "runtime_reachable": True,
            "validation_pass": False,
            "current_status": "partial",
            "probe_details": {"reason": "lean_binary_missing"},
        },
        "Qwen3-8B baseline worker": {
            "probe_executed": True,
            "runtime_reachable": True,
            "validation_pass": False,
            "current_status": "partial",
            "probe_details": {"runtime_reason": "contract_only"},
        },
        "MCP tool interface layer": {
            "probe_executed": True,
            "runtime_reachable": True,
            "validation_pass": True,
            "current_status": "partial",
            "probe_details": {"reason": "command_surface_only", "remediation_command": "python scripts/locked_stack.py inspect-mcp-health"},
        },
        "Docker/Open Interpreter bounded execution": {
            "probe_executed": True,
            "runtime_reachable": True,
            "validation_pass": False,
            "current_status": "partial",
            "probe_details": {"reason": "docker_binary_missing_or_unreachable"},
        },
    }
    matrix = build_component_health_matrix(probes)
    proof = build_free_mode_runtime_proof(probes, matrix)

    assert proof["assessment"] == "phase_3h_free_mode_runtime_proof"
    assert "Lean 4 formal verifier" in proof["summary"]["probe_partial"]
    assert "Qwen3-8B baseline worker" in proof["summary"]["probe_partial"]
    assert "MCP tool interface layer" in proof["summary"]["probe_partial"]
    assert "Docker/Open Interpreter bounded execution" in proof["summary"]["probe_partial"]
    assert isinstance(proof["partial_lane_details"], list)
    lean_lane = next(row for row in proof["partial_lane_details"] if row["component_name"] == "Lean 4 formal verifier")
    assert lean_lane["reason"] == "lean_binary_missing"
    assert "remediation_command" in lean_lane


def test_phase3c_partial_and_blocked_counts_are_reported() -> None:
    probes = {
        "LangGraph orchestrator": {
            "probe_executed": True,
            "runtime_reachable": True,
            "validation_pass": True,
            "current_status": "healthy",
            "probe_details": {"node_wiring": "constructed"},
        },
        "DuckDB analytics plane": {
            "probe_executed": True,
            "runtime_reachable": True,
            "validation_pass": True,
            "current_status": "healthy",
            "probe_details": {"read_after_write": True},
        },
        "Semantic Scholar intake": {
            "probe_executed": True,
            "runtime_reachable": False,
            "validation_pass": False,
            "current_status": "blocked",
            "probe_details": {"error": "network unavailable"},
        },
    }
    matrix = build_component_health_matrix(probes)
    proof = build_free_mode_runtime_proof(probes, matrix)

    assert "LangGraph orchestrator" in proof["summary"]["runtime_proven"]
    assert "DuckDB analytics plane" in proof["summary"]["runtime_proven"]
    assert "Semantic Scholar intake" in proof["summary"]["blocked"]
    assert proof["required_runtime_proven_count"] >= 2
    assert proof["healthy_count"] == len(proof["summary"]["runtime_proven"])
    assert proof["partial_count"] == len(proof["summary"]["probe_partial"])
    assert proof["blocked_count"] == len(proof["summary"]["blocked"])
    assert proof["optional_disabled_count"] == len(proof["summary"]["optional_disabled"])


def test_phase3c_source_uses_duckdb_path_and_fallback_tracer() -> None:
    source = open("services/stack_contract.py", encoding="utf-8").read()
    assert "DuckDBClient(cfg.duckdb_path)" in source
    assert "from services.observability.tracing import FallbackTracer" in source


def test_mcp_partial_is_non_blocking_for_core_readiness() -> None:
    rows = build_component_health_matrix({})
    required_map = {comp.component_name: comp.required_status for comp in LOCKED_COMPONENTS}
    for row in rows:
        status = required_map.get(row["component_name"], "required")
        if status == "required":
            row["current_status"] = "healthy"
        elif row["component_name"] == "MCP tool interface layer":
            row["current_status"] = "partial"
    proof = build_free_mode_runtime_proof(
        probe_results={
            "MCP tool interface layer": {
                "probe_executed": True,
                "runtime_reachable": True,
                "validation_pass": False,
                "current_status": "partial",
                "probe_details": {"reason": "manifest_and_registration_verified"},
            }
        },
        component_health=rows,
    )
    assert proof["free_mode_runtime_proven_for_core_stack"] is True
    assert proof["core_runtime_readiness"]["ready"] is True
    assert proof["advanced_interoperability_readiness"]["partial"] == ["MCP tool interface layer"]
    assert proof["advanced_interoperability_readiness"]["non_blocking_for_core_research_operation"] is True


def test_benchmark_only_lane_not_duplicated_between_optional_and_config_only() -> None:
    proof = build_free_mode_runtime_proof({}, build_component_health_matrix({}))
    assert "Qwen3.5-9B benchmark branch" in proof["summary"]["optional_disabled"]
    assert "Qwen3.5-9B benchmark branch" not in proof["summary"]["config_only"]
