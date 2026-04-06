from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from services.intake.mcp_server import mcp_capability_manifest, mcp_tool_health_report
from services.stack_contract import (
    STATUS_VOCABULARY,
    build_bounded_execution_contract,
    build_component_health_matrix,
    build_core_partials_bootstrap_report,
    build_cost_governance_report,
    build_cost_governance_runtime_truth_report,
    build_free_mode_runtime_proof,
    build_probe_health_aggregation,
    build_retrieval_literature_truth_report,
    build_runtime_preflight_report,
    build_stack_contract_report,
    run_component_probes,
)

DEFAULT_DIR = Path("artifacts") / "locked_stack"
PYTHON_RUNTIME_POLICY = {
    "primary_supported_runtime": "3.13.x",
    "supported_specifier": ">=3.13",
    "audit_lane_runtime": "3.14.x",
    "audit_lane_status": "experimental_non_blocking",
    "promotion_policy": "3.14 remains audit/experimental until intentionally promoted with full validation.",
}


def _write(name: str, payload: list[dict] | dict, output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / name
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def generate(output_dir: Path, with_probes: bool = False) -> dict[str, str]:
    probes = run_component_probes() if with_probes else {}
    component_health = build_component_health_matrix(probes)
    paths = {
        "stack_contract_report.json": _write("stack_contract_report.json", build_stack_contract_report(), output_dir),
        "component_health_matrix.json": _write("component_health_matrix.json", component_health, output_dir),
        "cost_governance_report.json": _write("cost_governance_report.json", build_cost_governance_report(), output_dir),
        "cost_governance_runtime_truth_report.json": _write(
            "cost_governance_runtime_truth_report.json",
            build_cost_governance_runtime_truth_report(probes),
            output_dir,
        ),
        "mcp_capability_manifest.json": _write("mcp_capability_manifest.json", mcp_capability_manifest(), output_dir),
        "mcp_tool_health_report.json": _write("mcp_tool_health_report.json", mcp_tool_health_report(), output_dir),
        "retrieval_literature_probe_report.json": _write(
            "retrieval_literature_probe_report.json", build_retrieval_literature_truth_report(probes), output_dir
        ),
        "bounded_execution_contract_report.json": _write(
            "bounded_execution_contract_report.json", build_bounded_execution_contract(), output_dir
        ),
        "probe_health_aggregation.json": _write("probe_health_aggregation.json", build_probe_health_aggregation(probes), output_dir),
        "runtime_preflight_report.json": _write("runtime_preflight_report.json", build_runtime_preflight_report(), output_dir),
        "free_mode_runtime_proof.json": _write(
            "free_mode_runtime_proof.json",
            build_free_mode_runtime_proof(probes, component_health),
            output_dir,
        ),
        "python_runtime_policy.json": _write("python_runtime_policy.json", PYTHON_RUNTIME_POLICY, output_dir),
    }
    return {name: str(path) for name, path in paths.items()}


def _operator_flow() -> list[str]:
    return [
        "make start-here",
        "make runtime-dashboard",
        "make bootstrap-core-runtime",
        "make verify-core-runtime",
        "make machine-ready",
        "RUN_ID=<run_id> make confidence-status",
        "RUN_ID=<run_id> make release-status",
    ]


def _load(path: Path) -> dict | list:
    return json.loads(path.read_text(encoding="utf-8"))


def _core_lane_summaries(bootstrap: dict[str, object]) -> list[dict[str, object]]:
    return [
        {
            "lane_key": lane.get("lane_key"),
            "readiness_level": lane.get("readiness_level"),
            "bootstrap_script": lane.get("bootstrap_script"),
            "verify_script": lane.get("verify_script"),
            "next_action": lane.get("next_action"),
            "remediation_command": lane.get("remediation_command"),
        }
        for lane in bootstrap.get("lanes", [])
        if isinstance(lane, dict)
    ]


def runtime_dashboard(output_dir: Path) -> int:
    paths = generate(output_dir, with_probes=True)
    free_mode = _load(output_dir / "free_mode_runtime_proof.json")
    bootstrap = build_core_partials_bootstrap_report()
    core_readiness = free_mode.get("core_runtime_readiness", {})
    lanes = {lane["lane_key"]: lane for lane in bootstrap["lanes"]}
    core_honestly_runtime_proven = bool(
        bootstrap["core_partial_count"] == 0
        and bootstrap["core_blocked_count"] == 0
        and free_mode.get("free_mode_runtime_proven_for_core_stack")
    )
    payload = {
        "ok": True,
        "command": "runtime-dashboard",
        "artifacts_refreshed": {
            "component_health_matrix": paths["component_health_matrix.json"],
            "runtime_preflight_report": paths["runtime_preflight_report.json"],
            "free_mode_runtime_proof": paths["free_mode_runtime_proof.json"],
        },
        "core_counts": {
            "core_required_count": bootstrap["core_required_count"],
            "core_runtime_proven_count": bootstrap["core_runtime_proven_count"],
            "core_partial_count": bootstrap["core_partial_count"],
            "core_blocked_count": bootstrap["core_blocked_count"],
        },
        "core_honestly_runtime_proven": core_honestly_runtime_proven,
        "bootstrap_command": "make bootstrap-core-runtime",
        "verify_command": "make verify-core-runtime",
        "next_action": (
            "make verify-core-runtime"
            if bootstrap["core_partial_count"] == 0 and bootstrap["core_blocked_count"] == 0
            else "make bootstrap-core-runtime"
        ),
        "status_glossary": {
            "missing": "Required runtime dependency is not present.",
            "installed_unverified": "Dependency appears installed but runtime proof has not passed.",
            "verified": "Dependency is installed and runtime proof passed.",
        },
        "lean_status": lanes["lean4"]["readiness_level"],
        "qwen_ollama_status": lanes["qwen3_8b"]["readiness_level"],
        "docker_bounded_execution_status": lanes["docker_open_interpreter"]["readiness_level"],
        "core_runtime_readiness": core_readiness,
        "core_lane_summaries": _core_lane_summaries(bootstrap),
        "mcp_classification": {
            "required_status": "advanced_optional",
            "runtime_gate_classification": "advanced_non_blocking",
            "blocks_core_readiness": False,
        },
        "python_runtime_policy": PYTHON_RUNTIME_POLICY,
    }
    print(json.dumps(payload, indent=2))
    return 0


def machine_ready(output_dir: Path) -> int:
    verify_commands = [
        ("lean4", [sys.executable, "scripts/verify_lean_runtime.py", "--json"]),
        ("qwen3_8b", [sys.executable, "scripts/verify_qwen_runtime.py", "--json"]),
        ("docker_open_interpreter", [sys.executable, "scripts/verify_docker_runtime.py", "--json"]),
    ]
    verify_results: list[dict[str, object]] = []
    for lane, cmd in verify_commands:
        completed = subprocess.run(cmd, capture_output=True, text=True, check=False)
        parsed: dict[str, object]
        try:
            parsed = json.loads(completed.stdout) if completed.stdout.strip() else {}
        except json.JSONDecodeError:
            parsed = {"lane": lane, "ok": False, "status": "failed", "summary": "invalid_json_output"}
        verify_results.append(
            {
                "lane": lane,
                "command": " ".join(cmd),
                "returncode": completed.returncode,
                "result": parsed,
            }
        )

    paths = generate(output_dir, with_probes=True)
    bootstrap = build_core_partials_bootstrap_report()
    lanes = {lane["lane_key"]: lane for lane in bootstrap["lanes"]}
    free_mode = _load(output_dir / "free_mode_runtime_proof.json")
    runtime_preflight = _load(output_dir / "runtime_preflight_report.json")
    status_map = {
        "verified": "verified",
        "missing": "missing",
        "installed_unreachable": "installed_unverified",
        "installed_unverified": "installed_unverified",
    }

    lane_status = {
        lane_key: {
            "status": status_map.get(lane["readiness_level"], "installed_unverified"),
            "raw_readiness_level": lane["readiness_level"],
            "next_action": lane.get("next_action"),
            "remediation_command": lane.get("remediation_command"),
        }
        for lane_key, lane in lanes.items()
    }
    core_runtime_proven = bool(
        bootstrap["core_partial_count"] == 0
        and bootstrap["core_blocked_count"] == 0
        and free_mode.get("free_mode_runtime_proven_for_core_stack")
    )
    payload = {
        "ok": core_runtime_proven,
        "command": "machine-ready",
        "operator_flow": _operator_flow(),
        "status_glossary": {
            "missing": "Runtime dependency absent.",
            "installed_unverified": "Dependency is installed/reachable but local runtime proof has not passed.",
            "verified": "Dependency is installed/reachable and local runtime proof passed.",
        },
        "lane_status": lane_status,
        "lane_verify_results": verify_results,
        "core_honestly_runtime_proven": core_runtime_proven,
        "core_counts": {
            "core_required_count": bootstrap["core_required_count"],
            "core_runtime_proven_count": bootstrap["core_runtime_proven_count"],
            "core_partial_count": bootstrap["core_partial_count"],
            "core_blocked_count": bootstrap["core_blocked_count"],
        },
        "runtime_preflight": runtime_preflight,
        "python_runtime_policy": PYTHON_RUNTIME_POLICY,
        "mcp_classification": {
            "required_status": "advanced_optional",
            "runtime_gate_classification": "advanced_non_blocking",
            "blocks_core_readiness": False,
        },
        "systemd_helpers": {
            "optional_recommended_for_persistent_machine": True,
            "install_command": "make install-systemd-helpers",
            "runbook": "docs/MACHINE_READY_RUNBOOK.md",
        },
        "artifacts_refreshed": {
            "runtime_preflight_report": paths["runtime_preflight_report.json"],
            "free_mode_runtime_proof": paths["free_mode_runtime_proof.json"],
            "component_health_matrix": paths["component_health_matrix.json"],
            "python_runtime_policy": paths["python_runtime_policy.json"],
        },
    }
    print(json.dumps(payload, indent=2))
    return 0 if core_runtime_proven else 1


def inspect(report_name: str, output_dir: Path) -> int:
    path = output_dir / report_name
    if not path.exists():
        generate(output_dir)
    print(json.dumps(_load(path), indent=2))
    return 0


def validate(output_dir: Path, with_probes: bool = False) -> int:
    generate(output_dir, with_probes=with_probes)
    checks: list[tuple[bool, str]] = []

    stack = _load(output_dir / "stack_contract_report.json")
    checks.append((isinstance(stack, list) and len(stack) >= 10, "stack contract must include locked components"))

    health = _load(output_dir / "component_health_matrix.json")
    checks.append((isinstance(health, list) and all("current_status" in row for row in health), "component health matrix shape"))
    checks.append((all(row["current_status"] in STATUS_VOCABULARY for row in health), "status vocabulary is strict"))

    cost = _load(output_dir / "cost_governance_report.json")
    qwen35 = [row for row in cost if row.get("component_name") == "Qwen3.5-9B benchmark branch"]
    checks.append((bool(qwen35 and qwen35[0].get("default_enabled") is False), "Qwen3.5-9B benchmark branch disabled by default"))

    mcp_manifest = _load(output_dir / "mcp_capability_manifest.json")
    checks.append((mcp_manifest.get("transport") == "stdio", "MCP transport should be stdio-first"))
    checks.append(
        (
            mcp_manifest.get("runtime_readiness") in {"manifest_only", "manifest_and_registration_verified"},
            "MCP runtime readiness is conservative",
        )
    )

    mcp_health = _load(output_dir / "mcp_tool_health_report.json")
    checks.append((bool(mcp_health.get("disabled_state_clarity")), "MCP disabled state clarity"))
    checks.append(
        (
            mcp_health.get("runtime_readiness")
            in {"command_present_only", "manifest_and_registration_verified", "partially_runtime_verified"},
            "MCP health report is conservative",
        )
    )

    bounded = _load(output_dir / "bounded_execution_contract_report.json")
    checks.append((bounded.get("unrestricted_execution_default") is False, "unrestricted execution must not be default"))
    free_mode = _load(output_dir / "free_mode_runtime_proof.json")
    checks.append((free_mode.get("assessment") == "phase_3h_free_mode_runtime_proof", "free-mode runtime proof artifact present"))

    payload = {
        "ok": all(ok for ok, _ in checks),
        "with_probes": with_probes,
        "checks": [{"ok": ok, "message": msg} for ok, msg in checks],
    }
    print(json.dumps(payload, indent=2))
    return 0 if payload["ok"] else 1


def doctor(output_dir: Path) -> int:
    generate(output_dir, with_probes=True)
    free_mode = _load(output_dir / "free_mode_runtime_proof.json")
    summary = free_mode.get("summary", {})
    core_readiness = free_mode.get("core_runtime_readiness", {})
    advanced_readiness = free_mode.get("advanced_interoperability_readiness", {})
    partial = summary.get("probe_partial", [])
    blocked = summary.get("blocked", [])
    next_action = "make validate-free-mode-runtime"
    if free_mode.get("free_mode_runtime_proven_for_core_stack"):
        next_action = "RUN_ID=<run_id> make release-status"
    payload = {
        "ok": True,
        "command": "doctor",
        "status": free_mode.get("status"),
        "core_runtime_ready": core_readiness.get("ready", free_mode.get("free_mode_runtime_proven_for_core_stack")),
        "advanced_interoperability_ready": advanced_readiness.get("fully_ready", False),
        "mcp_role": "advanced interoperability lane (non-blocking for core research readiness)",
        "counts": {
            "healthy": len(summary.get("runtime_proven", [])),
            "partial": len(partial),
            "blocked": len(blocked),
            "optional_disabled": len(summary.get("optional_disabled", [])),
        },
        "next_action": next_action,
        "partial_components": partial,
        "blocked_components": blocked,
        "partial_lane_details": free_mode.get("partial_lane_details", []),
        "core_partial_lane_details": free_mode.get("core_partial_lane_details", []),
        "advanced_interoperability_readiness": advanced_readiness,
    }
    print(json.dumps(payload, indent=2))
    return 0


def quickstart_check(output_dir: Path) -> int:
    generate(output_dir, with_probes=True)
    free_mode = _load(output_dir / "free_mode_runtime_proof.json")
    summary = free_mode.get("summary", {})
    advanced_readiness = free_mode.get("advanced_interoperability_readiness", {})
    payload = {
        "ok": True,
        "command": "quickstart-check",
        "operator_flow": _operator_flow(),
        "counts": {
            "healthy": len(summary.get("runtime_proven", [])),
            "partial": len(summary.get("probe_partial", [])),
            "blocked": len(summary.get("blocked", [])),
            "optional_disabled": len(summary.get("optional_disabled", [])),
        },
        "free_mode_runtime_proven_for_core_stack": free_mode.get("free_mode_runtime_proven_for_core_stack"),
        "core_runtime_readiness": free_mode.get("core_runtime_readiness", {}),
        "advanced_interoperability_readiness": advanced_readiness,
        "mcp_role": "advanced interoperability lane (non-blocking)",
        "python_runtime_policy": PYTHON_RUNTIME_POLICY,
        "partial_lane_details": free_mode.get("partial_lane_details", []),
        "next_action": (
            "RUN_ID=<run_id> make release-status"
            if free_mode.get("free_mode_runtime_proven_for_core_stack")
            else "Inspect partial/blocked lanes then rerun make validate-free-mode-runtime"
        ),
    }
    print(json.dumps(payload, indent=2))
    return 0


def start_here(output_dir: Path) -> int:
    generate(output_dir, with_probes=True)
    free_mode = _load(output_dir / "free_mode_runtime_proof.json")
    summary = free_mode.get("summary", {})
    advanced_readiness = free_mode.get("advanced_interoperability_readiness", {})
    payload = {
        "ok": True,
        "command": "start-here",
        "plain_summary": (
            "Core free-mode stack is runtime-proven."
            if free_mode.get("free_mode_runtime_proven_for_core_stack")
            else "Core free-mode stack is not yet fully runtime-proven; see partial lanes."
        ),
        "mcp_role": "MCP remains available as an advanced interoperability lane and does not block core research readiness.",
        "counts": {
            "required_components": free_mode.get("required_component_count"),
            "runtime_proven_required": free_mode.get("required_runtime_proven_count"),
            "healthy": len(summary.get("runtime_proven", [])),
            "partial": len(summary.get("probe_partial", [])),
            "blocked": len(summary.get("blocked", [])),
            "optional_disabled": len(summary.get("optional_disabled", [])),
        },
        "next_actions": _operator_flow()[1:],
        "partial_lane_details": free_mode.get("partial_lane_details", []),
        "core_runtime_readiness": free_mode.get("core_runtime_readiness", {}),
        "advanced_interoperability_readiness": advanced_readiness,
        "python_runtime_policy": PYTHON_RUNTIME_POLICY,
    }
    print(json.dumps(payload, indent=2))
    return 0


def setup_check(output_dir: Path) -> int:
    generate(output_dir, with_probes=True)
    free_mode = _load(output_dir / "free_mode_runtime_proof.json")
    summary = free_mode.get("summary", {})
    partial_lane_details = free_mode.get("partial_lane_details", [])
    core_partial_lane_details = free_mode.get("core_partial_lane_details", [])
    payload = {
        "ok": True,
        "command": "setup-check",
        "plain_summary": "Preflight setup check completed.",
        "counts": {
            "healthy": len(summary.get("runtime_proven", [])),
            "partial": len(summary.get("probe_partial", [])),
            "blocked": len(summary.get("blocked", [])),
            "optional_disabled": len(summary.get("optional_disabled", [])),
        },
        "free_mode_runtime_proven_for_core_stack": free_mode.get("free_mode_runtime_proven_for_core_stack"),
        "partial_lane_details": partial_lane_details,
        "core_partial_lane_details": core_partial_lane_details,
        "advanced_interoperability_readiness": free_mode.get("advanced_interoperability_readiness", {}),
        "python_runtime_policy": PYTHON_RUNTIME_POLICY,
        "next_action": (
            "make validate-free-mode-runtime"
            if not core_partial_lane_details
            else "Run listed remediation_command values for partial lanes, then rerun make validate-free-mode-runtime"
        ),
    }
    print(json.dumps(payload, indent=2))
    return 0


def clear_core_partials(output_dir: Path) -> int:
    paths = generate(output_dir, with_probes=True)
    free_mode = _load(output_dir / "free_mode_runtime_proof.json")
    preflight = _load(output_dir / "runtime_preflight_report.json")
    bootstrap = build_core_partials_bootstrap_report()
    payload = {
        "ok": True,
        "command": "clear-core-partials",
        "artifacts_refreshed": {
            "component_health_matrix": paths["component_health_matrix.json"],
            "runtime_preflight_report": paths["runtime_preflight_report.json"],
            "free_mode_runtime_proof": paths["free_mode_runtime_proof.json"],
        },
        "core_counts": {
            "core_required_count": free_mode.get("core_runtime_readiness", {}).get("required_component_count"),
            "core_runtime_proven_count": free_mode.get("core_runtime_readiness", {}).get("runtime_proven_required_count"),
            "core_partial_count": free_mode.get("core_runtime_readiness", {}).get("core_partial_count"),
            "core_blocked_count": free_mode.get("core_runtime_readiness", {}).get("core_blocked_count"),
        },
        "core_partial_bootstrap": bootstrap,
        "runtime_preflight": preflight,
        "next_action": (
            "make validate-real-runtime"
            if bootstrap.get("core_partial_count", 0) == 0 and bootstrap.get("core_blocked_count", 0) == 0
            else "Run listed remediation_command values for each lane, then rerun make clear-core-partials."
        ),
    }
    print(json.dumps(payload, indent=2))
    return 0


def bootstrap_core_runtime(output_dir: Path) -> int:
    paths = generate(output_dir, with_probes=True)
    bootstrap = build_core_partials_bootstrap_report()
    payload = {
        "ok": True,
        "command": "bootstrap-core-runtime",
        "artifacts_refreshed": {
            "component_health_matrix": paths["component_health_matrix.json"],
            "runtime_preflight_report": paths["runtime_preflight_report.json"],
            "free_mode_runtime_proof": paths["free_mode_runtime_proof.json"],
        },
        "core_lanes": bootstrap["lanes"],
        "core_lane_summaries": _core_lane_summaries(bootstrap),
        "core_counts": {
            "core_required_count": bootstrap["core_required_count"],
            "core_runtime_proven_count": bootstrap["core_runtime_proven_count"],
            "core_partial_count": bootstrap["core_partial_count"],
            "core_blocked_count": bootstrap["core_blocked_count"],
        },
        "operator_flow": _operator_flow(),
        "next_action": (
            "make machine-ready"
            if bootstrap["core_partial_count"] == 0 and bootstrap["core_blocked_count"] == 0
            else "Run each lane remediation_command, then rerun make bootstrap-core-runtime."
        ),
        "python_runtime_policy": PYTHON_RUNTIME_POLICY,
    }
    print(json.dumps(payload, indent=2))
    return 0


def verify_core_runtime(output_dir: Path) -> int:
    verify_commands = [
        ("lean4", [sys.executable, "scripts/verify_lean_runtime.py", "--json"]),
        ("qwen3_8b", [sys.executable, "scripts/verify_qwen_runtime.py", "--json"]),
        ("docker_open_interpreter", [sys.executable, "scripts/verify_docker_runtime.py", "--json"]),
    ]
    verify_results: list[dict[str, object]] = []
    for lane, cmd in verify_commands:
        completed = subprocess.run(cmd, capture_output=True, text=True, check=False)
        parsed: dict[str, object]
        try:
            parsed = json.loads(completed.stdout) if completed.stdout.strip() else {}
        except json.JSONDecodeError:
            parsed = {"lane": lane, "ok": False, "status": "failed", "summary": "invalid_json_output"}
        verify_results.append(
            {
                "lane": lane,
                "command": " ".join(cmd),
                "returncode": completed.returncode,
                "result": parsed,
            }
        )

    paths = generate(output_dir, with_probes=True)
    bootstrap = build_core_partials_bootstrap_report()
    by_lane = {row["lane_key"]: row for row in bootstrap["lanes"]}
    payload = {
        "ok": all(row["returncode"] == 0 for row in verify_results),
        "command": "verify-core-runtime",
        "verification_results": verify_results,
        "artifacts_refreshed": {
            "component_health_matrix": paths["component_health_matrix.json"],
            "runtime_preflight_report": paths["runtime_preflight_report.json"],
            "free_mode_runtime_proof": paths["free_mode_runtime_proof.json"],
        },
        "core_counts": {
            "core_required_count": bootstrap["core_required_count"],
            "core_runtime_proven_count": bootstrap["core_runtime_proven_count"],
            "core_partial_count": bootstrap["core_partial_count"],
            "core_blocked_count": bootstrap["core_blocked_count"],
        },
        "core_lane_status": {
            "lean4": by_lane["lean4"]["readiness_level"],
            "qwen3_8b": by_lane["qwen3_8b"]["readiness_level"],
            "docker_open_interpreter": by_lane["docker_open_interpreter"]["readiness_level"],
        },
        "core_lane_summaries": _core_lane_summaries(bootstrap),
        "next_action": (
            "make machine-ready"
            if bootstrap["core_partial_count"] == 0 and bootstrap["core_blocked_count"] == 0
            else "Run make bootstrap-core-runtime and execute each lane remediation_command."
        ),
        "python_runtime_policy": PYTHON_RUNTIME_POLICY,
    }
    print(json.dumps(payload, indent=2))
    return 0 if payload["ok"] else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Locked stack contract and MCP audit tools")
    parser.add_argument(
        "command",
        choices=[
            "generate",
            "inspect-stack-contract",
            "inspect-component-health",
            "inspect-cost-governance",
            "inspect-mcp-health",
            "validate-locked-stack",
            "probe-components",
            "validate-free-mode-runtime",
            "validate-real-runtime",
            "elite-check",
            "doctor",
            "quickstart-check",
            "start-here",
            "setup-check",
            "clear-core-partials",
            "bootstrap-core-runtime",
            "verify-core-runtime",
            "runtime-dashboard",
            "machine-ready",
        ],
    )
    parser.add_argument("--output-dir", default=str(DEFAULT_DIR))
    parser.add_argument("--with-probes", action="store_true")
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    if args.command == "generate":
        print(json.dumps(generate(output_dir, with_probes=args.with_probes), indent=2))
        return 0
    if args.command == "inspect-stack-contract":
        return inspect("stack_contract_report.json", output_dir)
    if args.command == "inspect-component-health":
        return inspect("component_health_matrix.json", output_dir)
    if args.command == "inspect-cost-governance":
        return inspect("cost_governance_report.json", output_dir)
    if args.command == "inspect-mcp-health":
        return inspect("mcp_tool_health_report.json", output_dir)
    if args.command == "validate-locked-stack":
        return validate(output_dir, with_probes=args.with_probes)
    if args.command == "probe-components":
        print(json.dumps(run_component_probes(), indent=2))
        return 0
    if args.command == "validate-free-mode-runtime":
        paths = generate(output_dir, with_probes=True)
        free_mode = _load(output_dir / "free_mode_runtime_proof.json")
        summary = {
            "ok": True,
            "command": "validate-free-mode-runtime",
            "artifacts": paths,
            "operator_summary": {
                "status": free_mode.get("status"),
                "free_mode_runtime_proven_for_core_stack": free_mode.get("free_mode_runtime_proven_for_core_stack"),
                "core_runtime_readiness": free_mode.get("core_runtime_readiness", {}),
                "advanced_interoperability_readiness": free_mode.get("advanced_interoperability_readiness", {}),
                "required_runtime_proven_count": free_mode.get("required_runtime_proven_count"),
                "required_component_count": free_mode.get("required_component_count"),
                "healthy_count": free_mode.get("healthy_count", len(free_mode.get("summary", {}).get("runtime_proven", []))),
                "partial_count": free_mode.get("partial_count", len(free_mode.get("summary", {}).get("probe_partial", []))),
                "blocked_count": free_mode.get("blocked_count", len(free_mode.get("summary", {}).get("blocked", []))),
                "optional_disabled_count": free_mode.get(
                    "optional_disabled_count",
                    len(free_mode.get("summary", {}).get("optional_disabled", [])),
                ),
                "blocked_components": free_mode.get("summary", {}).get("blocked", []),
                "partial_components": free_mode.get("summary", {}).get("probe_partial", []),
                "partial_lane_details": free_mode.get("partial_lane_details", []),
                "core_partial_lane_details": free_mode.get("core_partial_lane_details", []),
                "optional_disabled_components": free_mode.get("summary", {}).get("optional_disabled", []),
                "next_action": (
                    "RUN_ID=<run_id> make release-status"
                    if free_mode.get("free_mode_runtime_proven_for_core_stack")
                    else "Run make doctor and resolve listed core_partial_lane_details, then rerun make validate-free-mode-runtime"
                ),
            },
        }
        print(json.dumps(summary, indent=2))
        return 0
    if args.command == "validate-real-runtime":
        paths = generate(output_dir, with_probes=True)
        free_mode = _load(output_dir / "free_mode_runtime_proof.json")
        payload = {
            "ok": True,
            "command": "validate-real-runtime",
            "artifacts_refreshed": {
                "component_health_matrix": paths["component_health_matrix.json"],
                "free_mode_runtime_proof": paths["free_mode_runtime_proof.json"],
                "mcp_tool_health_report": paths["mcp_tool_health_report.json"],
                "cost_governance_runtime_truth_report": paths["cost_governance_runtime_truth_report.json"],
            },
            "operator_summary": {
                "healthy_count": free_mode.get("healthy_count", len(free_mode.get("summary", {}).get("runtime_proven", []))),
                "partial_count": free_mode.get("partial_count", len(free_mode.get("summary", {}).get("probe_partial", []))),
                "blocked_count": free_mode.get("blocked_count", len(free_mode.get("summary", {}).get("blocked", []))),
                "optional_disabled_count": free_mode.get(
                    "optional_disabled_count",
                    len(free_mode.get("summary", {}).get("optional_disabled", [])),
                ),
                "partial_lane_details": free_mode.get("partial_lane_details", []),
                "core_partial_lane_details": free_mode.get("core_partial_lane_details", []),
                "free_mode_runtime_proven_for_core_stack": free_mode.get("free_mode_runtime_proven_for_core_stack"),
                "core_runtime_readiness": free_mode.get("core_runtime_readiness", {}),
                "advanced_interoperability_readiness": free_mode.get("advanced_interoperability_readiness", {}),
                "mcp_role": "advanced interoperability lane (non-blocking for core readiness)",
                "next_action": (
                    "RUN_ID=<run_id> make confidence-status && RUN_ID=<run_id> make release-status"
                    if free_mode.get("free_mode_runtime_proven_for_core_stack")
                    else "Run make elite-check and execute listed remediation_command values for core_partial_lane_details."
                ),
            },
        }
        print(json.dumps(payload, indent=2))
        return 0
    if args.command == "elite-check":
        generate(output_dir, with_probes=True)
        preflight = _load(output_dir / "runtime_preflight_report.json")
        free_mode = _load(output_dir / "free_mode_runtime_proof.json")
        partial_details = free_mode.get("partial_lane_details", [])
        core_partial_details = free_mode.get("core_partial_lane_details", [])
        payload = {
            "ok": True,
            "command": "elite-check",
            "preflight": preflight,
            "counts": {
                "healthy_count": free_mode.get("healthy_count", len(free_mode.get("summary", {}).get("runtime_proven", []))),
                "partial_count": free_mode.get("partial_count", len(free_mode.get("summary", {}).get("probe_partial", []))),
                "blocked_count": free_mode.get("blocked_count", len(free_mode.get("summary", {}).get("blocked", []))),
                "optional_disabled_count": free_mode.get(
                    "optional_disabled_count",
                    len(free_mode.get("summary", {}).get("optional_disabled", [])),
                ),
            },
            "remaining_partial_lanes": [row.get("component_name") for row in partial_details],
            "remaining_core_partial_lanes": [row.get("component_name") for row in core_partial_details],
            "partial_lane_details": partial_details,
            "core_partial_lane_details": core_partial_details,
            "free_mode_runtime_proven_for_core_stack": free_mode.get("free_mode_runtime_proven_for_core_stack"),
            "core_runtime_readiness": free_mode.get("core_runtime_readiness", {}),
            "advanced_interoperability_readiness": free_mode.get("advanced_interoperability_readiness", {}),
            "mcp_role": "advanced interoperability lane (optional improvement; non-blocking for core research operation)",
            "next_action": (
                "make validate-real-runtime"
                if not free_mode.get("free_mode_runtime_proven_for_core_stack")
                else "RUN_ID=<run_id> make confidence-status"
            ),
        }
        print(json.dumps(payload, indent=2))
        return 0
    if args.command == "doctor":
        return doctor(output_dir)
    if args.command == "quickstart-check":
        return quickstart_check(output_dir)
    if args.command == "start-here":
        return start_here(output_dir)
    if args.command == "setup-check":
        return setup_check(output_dir)
    if args.command == "clear-core-partials":
        return clear_core_partials(output_dir)
    if args.command == "bootstrap-core-runtime":
        return bootstrap_core_runtime(output_dir)
    if args.command == "verify-core-runtime":
        return verify_core_runtime(output_dir)
    if args.command == "runtime-dashboard":
        return runtime_dashboard(output_dir)
    if args.command == "machine-ready":
        return machine_ready(output_dir)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
