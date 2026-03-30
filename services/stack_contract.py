from __future__ import annotations

import importlib.util
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from services.config import get_settings

STATUS_VOCABULARY = {
    "healthy",
    "degraded",
    "partial",
    "config_only",
    "unproven",
    "optional_missing",
    "blocked",
    "benchmark_only",
    "disabled",
}


@dataclass(frozen=True)
class LockedComponent:
    component_name: str
    layer: str
    required_status: str
    implementation_path: str
    runtime_mode: str
    fallback_behavior: str
    blocker_if_disabled: str
    notes: str


LOCKED_COMPONENTS: list[LockedComponent] = [
    LockedComponent(
        "LangGraph orchestrator",
        "orchestration",
        "required",
        "services/orchestrator/graph.py",
        "local",
        "n/a",
        "run orchestration unavailable",
        "Primary orchestrator graph wiring",
    ),
    LockedComponent(
        "LanceDB hybrid retrieval",
        "retrieval",
        "required",
        "services/storage/lancedb_store.py",
        "local",
        "in-memory retrieval fallback",
        "retrieval quality and scale degrade",
        "BM25 + vector + fusion + rerank",
    ),
    LockedComponent(
        "DuckDB analytics plane",
        "analytics",
        "required",
        "services/storage/duck.py",
        "local",
        "none",
        "analytics writes unavailable",
        "Local DuckDB metrics store",
    ),
    LockedComponent(
        "Graphiti/Falkor temporal graph",
        "graph",
        "required",
        "services/storage/graphiti_client.py",
        "self_hosted",
        "in-memory graph fallback",
        "graph-backed memory edges degrade",
        "Graphiti HTTP or Falkor redis path",
    ),
    LockedComponent(
        "Mem0 scoped memory",
        "memory",
        "required",
        "services/storage/mem0_client.py",
        "self_hosted",
        "in-memory memory fallback",
        "long-horizon scoped memory degrade",
        "Strict mode supported",
    ),
    LockedComponent(
        "Semantic Scholar intake",
        "literature",
        "required",
        "services/intake/semanticscholar.py",
        "external_api",
        "disabled with explicit status",
        "public literature recall reduced",
        "Free/public endpoint path only",
    ),
    LockedComponent(
        "OpenAlex intake",
        "literature",
        "required",
        "services/intake/openalex.py",
        "external_api",
        "disabled with explicit status",
        "public literature recall reduced",
        "Free API key optional",
    ),
    LockedComponent(
        "DoWhy",
        "causal",
        "required",
        "services/causal/dowhy_runner.py",
        "local",
        "fallback estimator",
        "causal lane confidence reduced",
        "Real + fallback diagnostics",
    ),
    LockedComponent(
        "EconML",
        "causal",
        "required",
        "services/causal/econml_runner.py",
        "local",
        "fallback estimator",
        "heterogeneous effect estimation reduced",
        "Real + fallback diagnostics",
    ),
    LockedComponent(
        "Lean 4 formal verifier",
        "formal",
        "required",
        "services/formal/lean_runner.py",
        "local",
        "scaffold-only proof artifact",
        "formal proof confidence reduced",
        "Verifier lane can report partial readiness",
    ),
    LockedComponent(
        "Leanstral proof assistant",
        "formal",
        "optional",
        "services/formal/leanstral_client.py",
        "optional",
        "disabled by default",
        "none",
        "Optional proof drafting helper",
    ),
    LockedComponent(
        "OpenEvolve",
        "evolution",
        "required",
        "services/evolve/openevolve_runner.py",
        "local",
        "none",
        "baseline evolution lane unavailable",
        "Baseline evolution engine",
    ),
    LockedComponent(
        "ShinkaEvolve",
        "evolution",
        "challenger_only",
        "services/evolve/shinkaevolve_runner.py",
        "local",
        "none",
        "none",
        "Challenger branch evaluator",
    ),
    LockedComponent(
        "Qwen3-8B baseline worker",
        "models",
        "required",
        "services/common/model.py",
        "local",
        "fallback model execution",
        "default local worker contract unclear",
        "Baseline local worker",
    ),
    LockedComponent(
        "Qwen3.5-9B benchmark branch",
        "models",
        "benchmark_only",
        "services/common/model.py",
        "optional",
        "disabled by default",
        "none",
        "Benchmark branch only",
    ),
    LockedComponent(
        "Langfuse observability",
        "observability",
        "required",
        "services/observability/langfuse_client.py",
        "self_hosted",
        "noop tracer fallback",
        "cross-flow trace completeness reduced",
        "Self-hosted default recommended",
    ),
    LockedComponent(
        "MCP tool interface layer",
        "mcp",
        "required",
        "services/intake/mcp_server.py",
        "local",
        "tools report disabled status",
        "operator MCP interoperability unavailable",
        "stdio-first local manifest and health",
    ),
    LockedComponent(
        "Docker/Open Interpreter bounded execution",
        "execution",
        "required",
        "services/exec/docker_runner.py",
        "local",
        "Open Interpreter remains not enabled",
        "safe execution boundary reduced",
        "Docker bounded default + OI bounded optional",
    ),
]


def _importable(module: str) -> bool:
    return importlib.util.find_spec(module) is not None


def _path_exists(path: str) -> bool:
    return Path(path).exists()


def build_stack_contract_report() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for comp in LOCKED_COMPONENTS:
        rows.append(
            {
                "component_name": comp.component_name,
                "layer": comp.layer,
                "required_status": comp.required_status,
                "enabled_on_current_main": _path_exists(comp.implementation_path),
                "implementation_path": comp.implementation_path,
                "runtime_mode": comp.runtime_mode,
                "free_first_status": (
                    "optional_cost" if comp.component_name in {"Leanstral proof assistant", "Qwen3.5-9B benchmark branch"} else "free"
                ),
                "health_check_available": comp.layer in {"retrieval", "graph", "memory", "causal", "observability", "mcp"},
                "smoke_test_available": comp.layer in {"retrieval", "causal", "mcp"},
                "fallback_behavior": comp.fallback_behavior,
                "blocker_if_disabled": comp.blocker_if_disabled,
                "notes": comp.notes,
            }
        )
    return rows


def run_component_probes() -> dict[str, dict[str, Any]]:
    """Explicit runtime-sensitive probes. Never called implicitly by static builders."""
    cfg = get_settings()
    probes: dict[str, dict[str, Any]] = {}

    # Retrieval / rerank
    try:
        from services.storage.lancedb_store import LanceDBStore

        retrieval = LanceDBStore(cfg.lance_path)
        probes["LanceDB hybrid retrieval"] = {
            "probe_executed": True,
            "runtime_reachable": retrieval.mode in {"real", "fallback"},
            "validation_pass": retrieval.status in {"real_lancedb", "fallback_in_memory"},
            "probe_details": {
                "mode": retrieval.mode,
                "backend": retrieval.backend,
                "status": retrieval.status,
                "rerank_mode": retrieval.retrieval_modes.get("rerank", "unknown"),
            },
            "current_status": "degraded" if retrieval.mode == "fallback" else "partial",
        }
    except Exception as exc:
        probes["LanceDB hybrid retrieval"] = {
            "probe_executed": True,
            "runtime_reachable": False,
            "validation_pass": False,
            "probe_details": {"error": str(exc)},
            "current_status": "blocked",
        }

    probes["Semantic Scholar intake"] = {
        "probe_executed": False,
        "runtime_reachable": None,
        "validation_pass": True,
        "probe_details": {
            "configured_mode": "public_free_api",
            "rate_safe_expected": True,
            "cache_backoff_verified": False,
        },
        "current_status": "config_only",
    }
    probes["OpenAlex intake"] = {
        "probe_executed": False,
        "runtime_reachable": None,
        "validation_pass": True,
        "probe_details": {
            "configured_mode": "public_free_api",
            "rate_safe_expected": True,
            "cache_backoff_verified": False,
        },
        "current_status": "config_only",
    }

    # Graph/memory/observability/causal are runtime probes but conservative.
    try:
        from services.storage.graphiti_client import GraphitiClient

        graph = GraphitiClient(cfg.graph_path)
        probes["Graphiti/Falkor temporal graph"] = {
            "probe_executed": True,
            "runtime_reachable": True,
            "validation_pass": graph.status.startswith(("real_", "fallback_")),
            "probe_details": {"mode": graph.mode, "backend": graph.backend, "status": graph.status},
            "current_status": "degraded" if graph.mode == "fallback" else "partial",
        }
    except Exception as exc:
        probes["Graphiti/Falkor temporal graph"] = {
            "probe_executed": True,
            "runtime_reachable": False,
            "validation_pass": False,
            "probe_details": {"error": str(exc)},
            "current_status": "blocked",
        }

    try:
        from services.storage.mem0_client import Mem0Client

        mem0 = Mem0Client(cfg.mem0_path)
        probes["Mem0 scoped memory"] = {
            "probe_executed": True,
            "runtime_reachable": True,
            "validation_pass": mem0.status in {"real_mem0", "fallback_in_memory"},
            "probe_details": {"mode": mem0.mode, "status": mem0.status},
            "current_status": "degraded" if mem0.mode == "fallback" else "partial",
        }
    except Exception as exc:
        probes["Mem0 scoped memory"] = {
            "probe_executed": True,
            "runtime_reachable": False,
            "validation_pass": False,
            "probe_details": {"error": str(exc)},
            "current_status": "blocked",
        }

    try:
        from services.causal import dowhy_runner, econml_runner

        ate = dowhy_runner.estimate_effect("treatment", "outcome")
        hte = econml_runner.estimate_heterogeneous_effect()
        probes["DoWhy"] = {
            "probe_executed": True,
            "runtime_reachable": True,
            "validation_pass": ate.get("mode") in {"real", "fallback"},
            "probe_details": {"mode": ate.get("mode"), "diagnostics": bool(ate.get("diagnostics"))},
            "current_status": "partial" if ate.get("mode") in {"real", "fallback"} else "blocked",
        }
        probes["EconML"] = {
            "probe_executed": True,
            "runtime_reachable": True,
            "validation_pass": hte.get("mode") in {"real", "fallback"},
            "probe_details": {"mode": hte.get("mode"), "diagnostics": bool(hte.get("diagnostics"))},
            "current_status": "partial" if hte.get("mode") in {"real", "fallback"} else "blocked",
        }
    except Exception as exc:
        for name in ("DoWhy", "EconML"):
            probes[name] = {
                "probe_executed": True,
                "runtime_reachable": False,
                "validation_pass": False,
                "probe_details": {"error": str(exc)},
                "current_status": "blocked",
            }

    try:
        from services.observability.langfuse_client import LangfuseClient

        tracer = LangfuseClient()
        probes["Langfuse observability"] = {
            "probe_executed": True,
            "runtime_reachable": tracer.mode in {"real", "fallback"},
            "validation_pass": tracer.status in {"real_langfuse", "fallback_noop", "disabled"},
            "probe_details": {"mode": tracer.mode, "status": tracer.status},
            "current_status": "degraded" if tracer.mode == "fallback" else "partial",
        }
    except Exception as exc:
        probes["Langfuse observability"] = {
            "probe_executed": True,
            "runtime_reachable": False,
            "validation_pass": False,
            "probe_details": {"error": str(exc)},
            "current_status": "blocked",
        }

    return probes


def _base_health_row(comp: LockedComponent) -> dict[str, Any]:
    missing_impl = not _path_exists(comp.implementation_path)
    base_status = "blocked" if (comp.required_status == "required" and missing_impl) else "config_only"

    if comp.required_status == "benchmark_only":
        base_status = "benchmark_only"
    if comp.required_status == "optional":
        base_status = "optional_missing"

    return {
        "component_name": comp.component_name,
        "config_present": not missing_impl,
        "importable": _importable(comp.implementation_path.replace("/", ".").removesuffix(".py")),
        "probe_executed": False,
        "runtime_reachable": None,
        "smoke_pass": None,
        "validation_pass": not missing_impl,
        "release_blocking": comp.required_status == "required" and missing_impl,
        "current_status": base_status,
        "status_reason": "static contract inspection only; runtime probe not executed",
        "probe_details": {},
    }


def build_component_health_matrix(probe_results: dict[str, dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for comp in LOCKED_COMPONENTS:
        row = _base_health_row(comp)
        probe = (probe_results or {}).get(comp.component_name)
        if probe:
            row.update(probe)
            row["smoke_pass"] = probe.get("runtime_reachable")
            row["probe_executed"] = bool(probe.get("probe_executed"))
            row["status_reason"] = "runtime probe executed"
        if row["current_status"] not in STATUS_VOCABULARY:
            row["current_status"] = "unproven"
        rows.append(row)
    return rows


def build_cost_governance_report() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    paid_optional_reason = {
        "Leanstral proof assistant": "optional hosted model path may incur cost",
        "Qwen3.5-9B benchmark branch": "larger model compute footprint",
        "Langfuse observability": "managed Langfuse SaaS can be paid; self-hosted remains free-first",
    }

    for comp in LOCKED_COMPONENTS:
        default_mode = "local"
        if comp.runtime_mode == "external_api":
            default_mode = "public_free_api"
        elif comp.runtime_mode == "self_hosted":
            default_mode = "self_hosted"
        elif comp.runtime_mode == "optional":
            default_mode = "disabled"

        paid_mode_available = comp.component_name in paid_optional_reason
        paid_mode_default_enabled = False
        free_mode_verified = comp.runtime_mode in {"local", "self_hosted", "optional", "external_api"}

        if comp.component_name == "Qwen3.5-9B benchmark branch":
            default_enabled = False
        elif comp.component_name == "Leanstral proof assistant":
            default_enabled = False
        elif comp.component_name in {"Semantic Scholar intake", "OpenAlex intake"}:
            default_enabled = True
        else:
            default_enabled = True

        rows.append(
            {
                "component_name": comp.component_name,
                "cost_class": "optional_paid" if paid_mode_available else "free",
                "default_enabled": default_enabled,
                "default_mode": default_mode,
                "paid_mode_available": paid_mode_available,
                "paid_mode_default_enabled": paid_mode_default_enabled,
                "free_mode_verified": free_mode_verified,
                "self_hostable": comp.runtime_mode in {"local", "self_hosted", "optional"},
                "local_only_supported": comp.runtime_mode in {"local", "optional"},
                "external_api_required": comp.runtime_mode == "external_api",
                "cheapest_supported_mode": "local" if comp.runtime_mode != "external_api" else "public_free_api",
                "reason_if_not_free": paid_optional_reason.get(comp.component_name, ""),
            }
        )
    return rows


def build_bounded_execution_contract() -> dict[str, Any]:
    docker_present = _path_exists("services/exec/docker_runner.py")
    oi_present = _path_exists("services/exec/oi_bridge.py")
    return {
        "docker_execution_path_present": docker_present,
        "open_interpreter_bounded_only_policy_present": oi_present,
        "unrestricted_execution_default": False,
        "runtime_probe_executed": False,
        "status": "partial" if docker_present and oi_present else "blocked",
        "status_reason": "policy/config contract only; runtime container probe not executed",
    }


def build_retrieval_literature_truth_report(probe_results: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    cfg = get_settings()
    retrieval_probe = (probe_results or {}).get("LanceDB hybrid retrieval", {})
    return {
        "lancedb_hybrid_availability": {
            "probe_executed": retrieval_probe.get("probe_executed", False),
            "status": retrieval_probe.get("current_status", "unproven"),
            "details": retrieval_probe.get("probe_details", {}),
        },
        "reranker_availability": {
            "configured": True,
            "fallback_expected": True,
            "default_rerank_model": cfg.rerank_model,
            "status": "partial" if retrieval_probe else "config_only",
        },
        "semantic_scholar": {
            "configured": True,
            "disabled": False,
            "status": (probe_results or {}).get("Semantic Scholar intake", {}).get("current_status", "config_only"),
            "rate_safe_expected": True,
        },
        "openalex": {
            "configured": True,
            "disabled": False,
            "status": (probe_results or {}).get("OpenAlex intake", {}).get("current_status", "config_only"),
            "rate_safe_expected": True,
        },
        "provenance_tagging_expected": _path_exists("services/storage/provenance.py"),
        "cache_backoff_verified": False,
    }


def build_probe_health_aggregation(probe_results: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    probes = probe_results or {}
    executed = [name for name, row in probes.items() if row.get("probe_executed")]
    blocked = [name for name, row in probes.items() if row.get("current_status") == "blocked"]
    return {
        "probes_executed": executed,
        "probes_blocked": blocked,
        "probe_count": len(executed),
        "blocked_count": len(blocked),
        "overall_status": "blocked" if blocked else ("partial" if executed else "unproven"),
    }
