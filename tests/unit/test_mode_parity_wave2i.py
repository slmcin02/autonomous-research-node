from __future__ import annotations

from services.config import Settings
from services.orchestrator.mode_parity import (
    build_mode_capability_manifest,
    build_real_mode_readiness_report,
    build_structural_parity_report,
    classify_mode,
    evaluate_adapter_contracts,
    mode_quality_delta,
)
from services.orchestrator.research_artifacts import validate_mode_quality_delta_report

SCHEMA = "2026-03-research-quality-v3-epistemic"


def test_classify_mode_labels_fallback_mixed_real() -> None:
    assert classify_mode({p: "fallback" for p in ("retrieval", "graph", "memory", "causal", "observability")}) == "fallback"
    assert classify_mode(
        {"retrieval": "real", "graph": "fallback", "memory": "fallback", "causal": "fallback", "observability": "fallback"}
    ) == "mixed"
    assert classify_mode({p: "real" for p in ("retrieval", "graph", "memory", "causal", "observability")}) == "real"


def test_capability_manifest_contains_required_capabilities() -> None:
    manifest = build_mode_capability_manifest(
        run_id="run_x",
        artifact_schema_version=SCHEMA,
        plane_details={
            "retrieval": {"mode": "fallback", "backend": "in_memory", "status": "fallback_in_memory"},
            "graph": {"mode": "fallback", "backend": "in_memory", "status": "fallback_in_memory"},
            "memory": {"mode": "fallback", "backend": "in_memory", "status": "fallback_in_memory"},
            "causal": {"mode": "fallback", "backend": "fallback_estimators", "status": "ok_fallback"},
            "observability": {"mode": "fallback", "backend": "noop", "status": "fallback_noop"},
        },
        adaptive_reasoning_summary={"enabled": True},
        research_agenda={"agenda_item_ids": ["a1"]},
    )
    assert manifest["mode_label"] == "fallback"
    assert "retrieval_backend" in manifest["capabilities"]
    assert "adaptive_reasoning" in manifest["capabilities"]
    assert "research_agenda" in manifest["capabilities"]


def test_adapter_contract_validation_works_with_evidence_payload() -> None:
    result = evaluate_adapter_contracts(
        run_id="run_x",
        artifact_schema_version=SCHEMA,
        retrieval_store=None,
        graph_client=None,
        mem0_client=None,
        tracer=None,
        probe_query="treatment",
        evidence_rows=[
            {
                "evidence_id": "ev-1",
                "source_id": "s1",
                "source_type": "paper",
                "text": "evidence",
                "retrieval_mode": "fallback_lexical",
            }
        ],
        memory_payload={"notes": [], "memory_mode": "fallback"},
    )
    assert isinstance(result["results"], list)
    assert any(row["adapter_family"] == "retrieval" for row in result["results"])


def test_structural_parity_report_flags_missing_artifacts() -> None:
    report = build_structural_parity_report(
        run_id="run_x",
        artifact_schema_version=SCHEMA,
        artifacts={
            "final_result": {
                "run_id": "run_x",
                "run_metadata": {},
                "selected_hypothesis_id": "h1",
                "epistemic_scorecard": {},
            },
            "run_summary": {
                "run_id": "run_x",
                "artifact_paths": {},
                "node_progress": [],
                "generated_at_utc": "2026-03-27T00:00:00+00:00",
            },
        },
    )
    assert report["status"] == "failed"
    assert "mode_capability_manifest" in report["missing_artifacts"]


def test_real_mode_readiness_reports_partial_blocked() -> None:
    settings = Settings.from_env()
    report = build_real_mode_readiness_report(
        run_id="run_x",
        artifact_schema_version=SCHEMA,
        settings=settings,
        plane_details={
            "retrieval": {"mode": "real", "status": "real_lancedb"},
            "graph": {"mode": "fallback", "status": "fallback_in_memory", "last_error": "graph offline"},
            "memory": {"mode": "real", "status": "real_mem0"},
            "observability": {"mode": "fallback", "status": "disabled_missing_credentials", "last_error": "missing credentials"},
        },
    )
    assert report["readiness"] in {"real_partially_blocked", "mixed_ready", "fallback_only"}
    assert isinstance(report["blockers"], list)


def test_mode_quality_delta_and_validator() -> None:
    left = {
        "mode_capability_manifest": {"mode_label": "fallback"},
        "evidence_package": {"evidence": [{"evidence_id": "e1"}]},
        "final_result": {
            "selected_hypothesis_id": "h1",
            "selected_claim_ledger": [{"claim_id": "c1", "verdict": "supported"}],
            "epistemic_scorecard": {"total_supported_claims": 1, "total_mixed_claims": 0, "total_unresolved_claims": 0},
        },
        "agenda_items": {"items": [{"agenda_item_id": "a1", "priority_score": 0.3}]},
        "carryover_unresolved_items": {"items": []},
        "real_mode_readiness_report": {"readiness": "fallback_only"},
    }
    right = {
        "mode_capability_manifest": {"mode_label": "mixed"},
        "evidence_package": {"evidence": [{"evidence_id": "e1"}, {"evidence_id": "e2"}]},
        "final_result": {
            "selected_hypothesis_id": "h2",
            "selected_claim_ledger": [{"claim_id": "c1", "verdict": "mixed"}],
            "epistemic_scorecard": {"total_supported_claims": 0, "total_mixed_claims": 1, "total_unresolved_claims": 0},
        },
        "agenda_items": {"items": [{"agenda_item_id": "a1", "priority_score": 0.8}]},
        "carryover_unresolved_items": {"items": [{"id": "u1"}]},
        "real_mode_readiness_report": {"readiness": "real_partially_blocked"},
    }
    delta = mode_quality_delta(left, right)
    payload = {"run_id": "run_x", "mode_label": "mixed", "deltas": [{"source_run_id": "run_prev", "delta": delta}]}
    assert validate_mode_quality_delta_report(payload) == []
    assert delta["evidence_count_delta"] == 1
