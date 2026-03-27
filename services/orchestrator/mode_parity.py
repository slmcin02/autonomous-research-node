from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from services.causal import dowhy_runner, econml_runner
from services.config import Settings

MODE_LABELS = {"fallback", "mixed", "real", "unknown"}
PLANE_ORDER = ("retrieval", "graph", "memory", "causal", "observability")


@dataclass
class ContractResult:
    adapter_family: str
    ok: bool
    status: str
    required_fields: list[str]
    observed_fields: list[str]
    issues: list[str]

    def model_dump(self) -> dict[str, Any]:
        return {
            "adapter_family": self.adapter_family,
            "ok": self.ok,
            "status": self.status,
            "required_fields": self.required_fields,
            "observed_fields": self.observed_fields,
            "issues": self.issues,
        }


def classify_mode(plane_modes: dict[str, str]) -> str:
    tracked = [plane_modes.get(plane, "unknown") for plane in PLANE_ORDER]
    if tracked and all(mode == "real" for mode in tracked):
        return "real"
    if tracked and all(mode == "fallback" for mode in tracked):
        return "fallback"
    if any(mode in {"real", "fallback"} for mode in tracked):
        return "mixed"
    return "unknown"


def build_mode_capability_manifest(
    *,
    run_id: str,
    artifact_schema_version: str,
    plane_details: dict[str, dict[str, Any]],
    adaptive_reasoning_summary: dict[str, Any],
    research_agenda: dict[str, Any],
) -> dict[str, Any]:
    plane_modes = {plane: str((detail or {}).get("mode", "unknown")) for plane, detail in plane_details.items()}
    mode_label = classify_mode(plane_modes)
    capabilities = {
        "retrieval_backend": {
            "active": bool(plane_details.get("retrieval", {}).get("backend")),
            "mode": plane_modes.get("retrieval", "unknown"),
            "backend": plane_details.get("retrieval", {}).get("backend", "unknown"),
            "status": plane_details.get("retrieval", {}).get("status", "unknown"),
        },
        "graph_backend": {
            "active": bool(plane_details.get("graph", {}).get("backend")),
            "mode": plane_modes.get("graph", "unknown"),
            "backend": plane_details.get("graph", {}).get("backend", "unknown"),
            "status": plane_details.get("graph", {}).get("status", "unknown"),
        },
        "memory_backend": {
            "active": bool(plane_details.get("memory", {}).get("backend")),
            "mode": plane_modes.get("memory", "unknown"),
            "backend": plane_details.get("memory", {}).get("backend", "unknown"),
            "status": plane_details.get("memory", {}).get("status", "unknown"),
        },
        "causal_backend": {
            "active": bool(plane_details.get("causal", {}).get("backend")),
            "mode": plane_modes.get("causal", "unknown"),
            "backend": plane_details.get("causal", {}).get("backend", "unknown"),
            "status": plane_details.get("causal", {}).get("status", "unknown"),
        },
        "observability_backend": {
            "active": bool(plane_details.get("observability", {}).get("backend")),
            "mode": plane_modes.get("observability", "unknown"),
            "backend": plane_details.get("observability", {}).get("backend", "unknown"),
            "status": plane_details.get("observability", {}).get("status", "unknown"),
        },
        "adaptive_reasoning": {
            "active": bool(adaptive_reasoning_summary),
            "mode": "enabled" if adaptive_reasoning_summary else "disabled",
            "status": "ok" if adaptive_reasoning_summary else "inactive",
        },
        "cross_run_memory": {
            "active": plane_modes.get("memory", "unknown") in {"real", "fallback"},
            "mode": plane_modes.get("memory", "unknown"),
            "status": plane_details.get("memory", {}).get("status", "unknown"),
        },
        "research_agenda": {
            "active": bool(research_agenda),
            "mode": "enabled" if research_agenda else "disabled",
            "status": "ok" if research_agenda else "inactive",
        },
    }

    return {
        "run_id": run_id,
        "artifact_schema_version": artifact_schema_version,
        "mode_label": mode_label,
        "plane_modes": plane_modes,
        "plane_details": plane_details,
        "capabilities": capabilities,
        "honesty_guards": {
            "reports_disabled_or_fallback_explicitly": True,
            "silent_downgrade_allowed": False,
        },
    }


def evaluate_adapter_contracts(
    *,
    run_id: str,
    artifact_schema_version: str,
    retrieval_store: Any | None,
    graph_client: Any | None,
    mem0_client: Any | None,
    tracer: Any | None,
    probe_query: str,
    evidence_rows: list[dict[str, Any]] | None = None,
    memory_payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    results: list[ContractResult] = []

    retrieval_rows = []
    if retrieval_store is not None:
        retrieval_rows = retrieval_store.query(probe_query, limit=1)
    elif evidence_rows:
        retrieval_rows = [evidence_rows[0]]
    retrieval_issues: list[str] = []
    observed_retrieval_fields: list[str] = []
    if retrieval_rows:
        row = retrieval_rows[0].model_dump() if hasattr(retrieval_rows[0], "model_dump") else dict(retrieval_rows[0])
        observed_retrieval_fields = sorted(row.keys())
        for field in ["evidence_id", "source_id", "source_type", "text", "retrieval_mode"]:
            if field not in row:
                retrieval_issues.append(f"missing field {field}")
    else:
        retrieval_issues.append("probe query returned no rows")

    results.append(
        ContractResult(
            adapter_family="retrieval",
            ok=not retrieval_issues,
            status=getattr(retrieval_store, "status", "unknown"),
            required_fields=["evidence_id", "source_id", "source_type", "text", "retrieval_mode"],
            observed_fields=observed_retrieval_fields,
            issues=retrieval_issues,
        )
    )

    graph_rows = graph_client.search_related("contract_probe_entity") if graph_client is not None else []
    graph_issues: list[str] = []
    observed_graph_fields: list[str] = []
    if graph_rows:
        observed_graph_fields = sorted(graph_rows[0].keys())
        for field in ["src", "rel", "dst", "provenance"]:
            if field not in graph_rows[0]:
                graph_issues.append(f"missing field {field}")
    results.append(
        ContractResult(
            adapter_family="graph",
            ok=not graph_issues,
            status=getattr(graph_client, "status", "unknown"),
            required_fields=["src", "rel", "dst", "provenance"],
            observed_fields=observed_graph_fields,
            issues=graph_issues,
        )
    )

    if memory_payload is None:
        memory_payload = mem0_client.recall("contract_probe") if mem0_client is not None else {}
    memory_issues: list[str] = []
    observed_memory_fields = sorted(memory_payload.keys()) if isinstance(memory_payload, dict) else []
    for field in ["notes", "memory_mode"]:
        if not isinstance(memory_payload, dict) or field not in memory_payload:
            memory_issues.append(f"missing field {field}")
    results.append(
        ContractResult(
            adapter_family="memory",
            ok=not memory_issues,
            status=getattr(mem0_client, "status", "unknown") if mem0_client is not None else "unknown",
            required_fields=["notes", "memory_mode"],
            observed_fields=observed_memory_fields,
            issues=memory_issues,
        )
    )

    causal_issues: list[str] = []
    observed_causal_fields: list[str] = []
    ate = dowhy_runner.estimate_effect("treatment", "outcome")
    hte = econml_runner.estimate_heterogeneous_effect()
    merged = {"ate": ate, "hte": hte}
    observed_causal_fields = sorted(ate.keys())
    for field in ["estimate", "diagnostics", "mode"]:
        if field not in ate:
            causal_issues.append(f"ate missing field {field}")
    if "mode" not in hte:
        causal_issues.append("hte missing field mode")
    results.append(
        ContractResult(
            adapter_family="causal",
            ok=not causal_issues,
            status=f"ok_{ate.get('mode', 'unknown')}_{hte.get('mode', 'unknown')}",
            required_fields=["estimate", "diagnostics", "mode"],
            observed_fields=observed_causal_fields,
            issues=causal_issues,
        )
    )

    obs_issues: list[str] = []
    observed_obs_fields = sorted(
        [field for field in ["mode", "backend", "status", "last_error"] if hasattr(tracer, field)]
    )
    for field in ["mode", "backend", "status"]:
        if not hasattr(tracer, field):
            obs_issues.append(f"missing attribute {field}")
    results.append(
        ContractResult(
            adapter_family="observability",
            ok=not obs_issues,
            status=getattr(tracer, "status", "unknown"),
            required_fields=["mode", "backend", "status"],
            observed_fields=observed_obs_fields,
            issues=obs_issues,
        )
    )

    overall_ok = all(row.ok for row in results)
    return {
        "run_id": run_id,
        "artifact_schema_version": artifact_schema_version,
        "overall_ok": overall_ok,
        "results": [row.model_dump() for row in results],
        "causal_probe": merged,
    }


def build_real_mode_readiness_report(
    *,
    run_id: str,
    artifact_schema_version: str,
    settings: Settings,
    plane_details: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    checks = {
        "graph_backend_selection": settings.validate_graph_backend_selection(),
        "graphiti_contract": settings.validate_graphiti_runtime_contract(),
        "mem0_strict_startup": settings.validate_mem0_strict_startup(),
        "embedding_provider": settings.validate_embedding_provider_selection(),
        "rerank_settings": settings.validate_rerank_settings(),
        "langfuse_enablement": settings.validate_langfuse_enablement(),
    }
    blockers = [f"config:{name}:{msg}" for name, (ok, msg) in checks.items() if not ok]
    plane_modes = {plane: str((detail or {}).get("mode", "unknown")) for plane, detail in plane_details.items()}
    required_planes = ("retrieval", "graph", "memory", "observability")
    real_ready = all(plane_modes.get(plane) == "real" for plane in required_planes) and not blockers
    fallback_only = all(plane_modes.get(plane) == "fallback" for plane in required_planes)
    mixed_ready = not real_ready and any(plane_modes.get(plane) == "real" for plane in required_planes)

    if real_ready:
        readiness = "real_ready"
    elif fallback_only and not mixed_ready:
        readiness = "fallback_only"
    elif mixed_ready and blockers:
        readiness = "real_partially_blocked"
    elif mixed_ready:
        readiness = "mixed_ready"
    else:
        readiness = "fallback_only"

    for plane in required_planes:
        detail = plane_details.get(plane, {})
        mode = detail.get("mode", "unknown")
        if mode != "real":
            blocker = detail.get("last_error") or detail.get("blocker")
            if blocker:
                blockers.append(f"{plane}:{blocker}")

    return {
        "run_id": run_id,
        "artifact_schema_version": artifact_schema_version,
        "readiness": readiness,
        "plane_modes": plane_modes,
        "checks": {name: {"ok": ok, "message": message} for name, (ok, message) in checks.items()},
        "blockers": sorted(set(blockers)),
        "silent_downgrade_allowed": False,
    }


def build_structural_parity_report(
    *,
    run_id: str,
    artifact_schema_version: str,
    artifacts: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    required_artifacts = [
        "final_result",
        "run_summary",
        "mode_capability_manifest",
        "adapter_contract_results",
        "real_mode_readiness_report",
    ]
    missing_artifacts = [name for name in required_artifacts if name not in artifacts]

    required_fields = {
        "final_result": ["run_id", "selected_hypothesis_id", "epistemic_scorecard", "run_metadata"],
        "run_summary": ["run_id", "artifact_paths", "node_progress", "generated_at_utc"],
        "mode_capability_manifest": ["run_id", "mode_label", "plane_modes", "capabilities"],
        "adapter_contract_results": ["run_id", "overall_ok", "results"],
        "real_mode_readiness_report": ["run_id", "readiness", "blockers", "checks"],
    }
    field_errors: list[str] = []
    richer_fields_allowed = {
        "final_result": ["agenda_items", "cross_run_delta_summary", "adaptive_reasoning_summary"],
        "mode_capability_manifest": ["plane_details"],
    }

    for artifact_name, fields in required_fields.items():
        payload = artifacts.get(artifact_name, {})
        if not isinstance(payload, dict):
            field_errors.append(f"{artifact_name} payload missing or invalid")
            continue
        for field in fields:
            if field not in payload:
                field_errors.append(f"{artifact_name} missing field {field}")

    status = "ok" if not missing_artifacts and not field_errors else "failed"
    return {
        "run_id": run_id,
        "artifact_schema_version": artifact_schema_version,
        "status": status,
        "required_artifacts": required_artifacts,
        "missing_artifacts": missing_artifacts,
        "field_errors": field_errors,
        "node_progression": artifacts.get("run_summary", {}).get("node_progress", []),
        "lineage_fields": {
            "run_fingerprint": artifacts.get("final_result", {}).get("run_metadata", {}).get("run_fingerprint"),
            "query_fingerprint": (
                artifacts.get("final_result", {})
                .get("run_metadata", {})
                .get("query_snapshot", {})
                .get("query_fingerprint")
            ),
        },
        "richer_fields_allowed": richer_fields_allowed,
    }


def _claim_verdict_map(final_result: dict[str, Any]) -> dict[str, str]:
    return {
        row.get("claim_id", f"claim_{idx}"): row.get("verdict", "unknown")
        for idx, row in enumerate(final_result.get("selected_claim_ledger", []))
        if isinstance(row, dict)
    }


def mode_quality_delta(left: dict[str, dict[str, Any]], right: dict[str, dict[str, Any]]) -> dict[str, Any]:
    left_final = left.get("final_result", {})
    right_final = right.get("final_result", {})
    left_score = left_final.get("epistemic_scorecard", {})
    right_score = right_final.get("epistemic_scorecard", {})
    left_agenda = {row.get("agenda_item_id"): row for row in left.get("agenda_items", {}).get("items", []) if isinstance(row, dict)}
    right_agenda = {row.get("agenda_item_id"): row for row in right.get("agenda_items", {}).get("items", []) if isinstance(row, dict)}

    claim_verdicts_left = _claim_verdict_map(left_final)
    claim_verdicts_right = _claim_verdict_map(right_final)

    return {
        "left_mode": left.get("mode_capability_manifest", {}).get("mode_label", "unknown"),
        "right_mode": right.get("mode_capability_manifest", {}).get("mode_label", "unknown"),
        "evidence_count_delta": len(right.get("evidence_package", {}).get("evidence", []))
        - len(left.get("evidence_package", {}).get("evidence", [])),
        "selected_hypothesis": {
            "left": left_final.get("selected_hypothesis_id"),
            "right": right_final.get("selected_hypothesis_id"),
            "changed": left_final.get("selected_hypothesis_id") != right_final.get("selected_hypothesis_id"),
        },
        "claim_verdict_differences": {
            "only_left": sorted(set(claim_verdicts_left) - set(claim_verdicts_right)),
            "only_right": sorted(set(claim_verdicts_right) - set(claim_verdicts_left)),
            "changed": [
                {
                    "claim_id": claim_id,
                    "left": claim_verdicts_left[claim_id],
                    "right": claim_verdicts_right[claim_id],
                }
                for claim_id in sorted(set(claim_verdicts_left) & set(claim_verdicts_right))
                if claim_verdicts_left[claim_id] != claim_verdicts_right[claim_id]
            ],
        },
        "confidence_differences": {
            "supported_delta": right_score.get("total_supported_claims", 0) - left_score.get("total_supported_claims", 0),
            "mixed_delta": right_score.get("total_mixed_claims", 0) - left_score.get("total_mixed_claims", 0),
            "unresolved_delta": right_score.get("total_unresolved_claims", 0) - left_score.get("total_unresolved_claims", 0),
        },
        "contradiction_coverage_differences": {
            "left_contradicting_evidence": len(left_score.get("strongest_contradicting_evidence_ids", [])),
            "right_contradicting_evidence": len(right_score.get("strongest_contradicting_evidence_ids", [])),
            "left_supporting_evidence": len(left_score.get("strongest_supporting_evidence_ids", [])),
            "right_supporting_evidence": len(right_score.get("strongest_supporting_evidence_ids", [])),
        },
        "agenda_priority_differences": [
            {
                "agenda_item_id": agenda_id,
                "left_priority": left_agenda[agenda_id].get("priority_score"),
                "right_priority": right_agenda[agenda_id].get("priority_score"),
            }
            for agenda_id in sorted(set(left_agenda) & set(right_agenda))
            if left_agenda[agenda_id].get("priority_score") != right_agenda[agenda_id].get("priority_score")
        ],
        "unresolved_item_delta": len(right.get("carryover_unresolved_items", {}).get("items", []))
        - len(left.get("carryover_unresolved_items", {}).get("items", [])),
        "readiness": {
            "left": left.get("real_mode_readiness_report", {}).get("readiness", "unknown"),
            "right": right.get("real_mode_readiness_report", {}).get("readiness", "unknown"),
        },
    }
