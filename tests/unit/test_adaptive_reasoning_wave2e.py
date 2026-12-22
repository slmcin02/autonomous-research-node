from __future__ import annotations

from services.orchestrator.nodes import adaptive_reasoner, analyst, critic, planner, retriever, reviser
from services.orchestrator.research_artifacts import compare_runs_payload, validate_or_raise
from services.orchestrator.state import EvidencePacket, RunState


class _Tracer:
    def trace(self, *_args, **_kwargs):
        return None


class _RetrievalClient:
    mode = "fallback"
    backend = "inmemory"
    retrieval_modes = {"vector": "fallback", "lexical": "fallback"}

    def query(self, query: str, limit: int = 5, *, project_id=None):
        del limit
        query_lower = query.lower()
        if "contrary evidence" in query_lower:
            scores = [0.61, 0.45]
            title_prefix = "Contradicting"
        elif "independent evidence" in query_lower:
            scores = [0.87, 0.73]
            title_prefix = "Followup"
        elif "alternative contextual assumptions" in query_lower:
            scores = [0.16, 0.15, 0.12]
            title_prefix = "Alt"
        elif "mediating mechanisms" in query_lower:
            scores = [0.38, 0.34, 0.31]
            title_prefix = "Mech"
        else:
            scores = [0.81, 0.72, 0.66]
            title_prefix = "Seed"
        packets = []
        for idx, score in enumerate(scores, start=1):
            packets.append(
                EvidencePacket(
                    evidence_id=f"ev_{abs(hash(query)) % 10000}_{idx}",
                    source_type="doc",
                    source_id=f"doc_{idx}",
                    title=f"{title_prefix} Doc {idx}",
                    locator={"chunk": idx},
                    text=f"{title_prefix} evidence {idx} for {query}",
                    score=score,
                    retrieval_mode="fallback",
                    timestamp_ingested="2026-03-27T00:00:00+00:00",
                )
            )
        return packets


class _GraphClient:
    mode = "fallback"
    backend = "networkx"

    def add_edge(self, *_args, **_kwargs):
        return None

    def search_related(self, _run_id: str):
        return []


def _state() -> RunState:
    state = RunState(run_id="run_wave2e", user_query="What is the causal impact of treatment on outcomes?")
    state.run_metadata = {"artifact_schema_version": "2026-03-research-quality-v3-epistemic"}
    return state


def _run_pre_adaptive() -> RunState:
    state = planner.run(_state(), memory={"notes": []}, tracer=_Tracer())
    state = retriever.run(state, _RetrievalClient(), _GraphClient(), tracer=_Tracer())
    state = analyst.run(state)
    state = critic.run(state)
    state = reviser.run(state)
    return state


def _force_gap(state: RunState) -> RunState:
    state.hypotheses[0]["claim_ledger"][0]["verdict"] = "unresolved"
    state.hypotheses[0]["claim_ledger"][0]["coverage_score"] = 0.2
    state.hypotheses[0]["claim_ledger"][0]["support_evidence_ids"] = []
    state.hypotheses[0]["claim_ledger"][0]["contradicting_evidence_ids"] = []
    return state


def test_evidence_gap_detection_and_targeted_retrieval_outputs() -> None:
    state = _force_gap(_run_pre_adaptive())
    state = adaptive_reasoner.run(state, _RetrievalClient(), tracer=_Tracer())
    assert state.evidence_gap_records
    assert state.followup_retrieval_results
    assert state.challenger_retrieval_results
    assert all(row["stage"] == "followup" for row in state.followup_retrieval_results)
    assert all(row["stage"] == "challenger" for row in state.challenger_retrieval_results)
    assert all("round_index" in row for row in state.followup_retrieval_results)
    assert any(item.get("adaptive_provenance", {}).get("stage") == "followup" for item in state.evidence_package["evidence"])
    assert any(item.get("adaptive_provenance", {}).get("stage") == "challenger" for item in state.evidence_package["evidence"])
    assert any("novelty_assessment" in item for item in state.evidence_package["evidence"])


def test_readjudication_deltas_emit_before_after_claim_changes() -> None:
    state = _force_gap(_run_pre_adaptive())
    state = adaptive_reasoner.run(state, _RetrievalClient(), tracer=_Tracer())
    assert isinstance(state.readjudication_deltas, list)
    assert state.readjudication_deltas
    first = state.readjudication_deltas[0]
    assert "before_adjudication" in first
    assert "after_adjudication" in first
    assert "claim_deltas" in first
    assert isinstance(state.adaptive_reasoning_summary, dict)
    assert "claims_changed_after_followup" in state.adaptive_reasoning_summary
    assert "round_summaries" in state.adaptive_reasoning_summary
    assert state.adaptive_reasoning_summary["rounds_run"] >= 1


def test_multi_round_controller_persists_stop_rules_and_convergence() -> None:
    state = _force_gap(_run_pre_adaptive())
    state = adaptive_reasoner.run(state, _RetrievalClient(), tracer=_Tracer())
    summary = state.adaptive_reasoning_summary
    assert summary["mode"] == "fallback"
    assert summary["max_rounds"] == 3
    assert summary["rounds_run"] <= summary["max_rounds"]
    assert isinstance(summary.get("stop_rules_fired"), list)
    assert summary["stop_rules_fired"]
    assert isinstance(summary.get("round_summaries"), list)
    assert summary["round_summaries"]
    assert all("novelty_breakdown" in row for row in summary["round_summaries"])
    assert any(
        rule in summary["stop_rules_fired"]
        for rule in (
            "round_limit_reached",
            "no_meaningful_new_evidence_added",
            "hypothesis_ranking_stabilized",
            "no_meaningful_claim_verdict_changes",
        )
    )


def test_adaptive_artifact_contract_and_compare_highlights() -> None:
    state = _force_gap(_run_pre_adaptive())
    state = adaptive_reasoner.run(state, _RetrievalClient(), tracer=_Tracer())
    payload = {
        "hypotheses": {
            "run_id": state.run_id,
            "artifact_schema_version": state.run_metadata["artifact_schema_version"],
            "hypotheses": state.hypotheses,
            "ranking": [{"hypothesis_id": h["hypothesis_id"], "rank": idx + 1} for idx, h in enumerate(state.hypotheses)],
            "selected_hypothesis_id": state.hypotheses[0]["hypothesis_id"],
        },
        "evidence_package": state.evidence_package,
        "synthesis": state.synthesis_output,
        "critique": state.critique_output,
        "evidence_gap_records": {"run_id": state.run_id, "records": state.evidence_gap_records},
        "followup_retrieval_results": {"run_id": state.run_id, "results": state.followup_retrieval_results},
        "challenger_retrieval_results": {"run_id": state.run_id, "results": state.challenger_retrieval_results},
        "readjudication_deltas": {"run_id": state.run_id, "deltas": state.readjudication_deltas},
        "cross_run_memory_snapshot": {
            "run_id": state.run_id,
            "selected_hypothesis": {},
            "hypothesis_ranking": [],
            "claim_ledger": [],
            "unresolved_claims": [],
            "evidence_gaps": [],
            "useful_followup_queries": [],
            "challenger_queries": [],
            "stop_reasons": [],
            "convergence_summary": {},
        },
        "reused_prior_run_items": {
            "run_id": state.run_id,
            "source_run_ids": [],
            "seed_hypotheses": [],
            "watchlist_unresolved_claims": [],
            "seed_evidence_gaps": [],
            "proposed_followup_queries": [],
            "proposed_challenger_queries": [],
        },
        "carryover_unresolved_items": {"run_id": state.run_id, "items": []},
        "cross_run_delta_summary": {
            "run_id": state.run_id,
            "source_run_ids": [],
            "reused_hypotheses_count": 0,
            "reused_unresolved_claims_count": 0,
            "reused_followup_query_count": 0,
            "prior_vs_current_verdicts": {"prior": {}, "current": {}},
            "confidence_changes": [],
            "stop_reason_diff": {"removed": [], "added": []},
        },
        "research_agenda": {
            "run_id": state.run_id,
            "source_run_ids": [state.run_id],
            "agenda_item_ids": [],
            "top_priority_action_queue": [],
        },
        "agenda_items": {"run_id": state.run_id, "items": []},
        "agenda_priority_scores": {"run_id": state.run_id, "scores": []},
        "program_summary": {
            "run_id": state.run_id,
            "what_matters_most_next": [],
            "likely_receive_another_run": [],
            "should_be_deferred": [],
            "unresolved_across_multiple_runs": [],
            "action_queue": [],
        },
        "persistent_carryover_items": {"run_id": state.run_id, "items": []},
        "top_priority_action_queue": {"run_id": state.run_id, "queue": []},
        "mode_capability_manifest": {
            "run_id": state.run_id,
            "mode_label": "fallback",
            "plane_modes": {},
            "capabilities": {},
        },
        "adapter_contract_results": {"run_id": state.run_id, "overall_ok": True, "results": []},
        "structural_parity_report": {
            "run_id": state.run_id,
            "status": "ok",
            "required_artifacts": [],
            "missing_artifacts": [],
        },
        "mode_quality_delta_report": {"run_id": state.run_id, "mode_label": "fallback", "deltas": []},
        "real_mode_readiness_report": {"run_id": state.run_id, "readiness": "fallback_only", "blockers": [], "checks": {}},
        "benchmark_corpus_manifest": {
            "run_id": state.run_id,
            "corpus_id": "phase2j",
            "cases": [
                {
                    "case_id": "c1",
                    "family": "reasoning_quality",
                    "description": "d",
                    "inputs": {"metric": "reasoning_supported_or_mixed_rate"},
                    "expected_outcomes": {"target_behavior": "good"},
                    "expected_thresholds": {"min": 0.5},
                    "severity": "high",
                }
            ],
        },
        "benchmark_results": {
            "run_id": state.run_id,
            "pass_rate": 1.0,
            "case_results": [{"case_id": "c1", "family": "reasoning_quality", "pass": True}],
            "family_summary": [{"family": "reasoning_quality", "pass_rate": 1.0}],
        },
        "acceptance_gate_results": {
            "run_id": state.run_id,
            "failed_gate_ids": [],
            "gates": [
                {
                    "gate_id": "artifact_integrity_gate",
                    "status": "pass",
                    "threshold": {"equals": 0},
                    "observed_value": 0,
                    "pass": True,
                    "rationale": "ok",
                }
            ],
        },
        "promotion_decision_report": {
            "run_id": state.run_id,
            "decision": "fallback_only_promotable",
            "evidence": {"failed_gate_ids": []},
            "justification": "ok",
        },
        "trust_signal_summary": {
            "run_id": state.run_id,
            "confidence_discipline_score": 1.0,
            "contradiction_handling_score": 1.0,
            "unresolved_item_discipline_score": 1.0,
            "agenda_quality_score": 1.0,
            "mode_parity_confidence": 1.0,
            "benchmark_reliability_summary": {"pass_rate": 1.0},
        },
        "final_result": {
            "run_id": state.run_id,
            "claims": [],
            "run_metadata": state.run_metadata,
            "selected_hypothesis_id": state.hypotheses[0]["hypothesis_id"],
            "selected_claim_ledger": state.hypotheses[0].get("claim_ledger", []),
            "epistemic_scorecard": {
                "selected_hypothesis_id": state.hypotheses[0]["hypothesis_id"],
                "selected_claim_verdicts": [],
                "total_supported_claims": 0,
                "total_mixed_claims": 0,
                "total_unresolved_claims": 0,
                "total_unsupported_claims": 0,
                "strongest_supporting_evidence_ids": [],
                "strongest_contradicting_evidence_ids": [],
                "final_confidence_rationale": "test",
            },
            "hypothesis_ranking": [],
            "revision_quality_signals": [],
            "artifact_schema_versions": {k: "2026-03-research-quality-v3-epistemic" for k in (
                "hypotheses",
                "evidence_package",
                "synthesis",
                "critique",
                "evidence_gap_records",
                "followup_retrieval_results",
                "challenger_retrieval_results",
                "readjudication_deltas",
                "cross_run_memory_snapshot",
                "reused_prior_run_items",
                "carryover_unresolved_items",
                "cross_run_delta_summary",
                "research_agenda",
                "agenda_items",
                "agenda_priority_scores",
                "program_summary",
                "persistent_carryover_items",
                "top_priority_action_queue",
                "mode_capability_manifest",
                "adapter_contract_results",
                "structural_parity_report",
                "mode_quality_delta_report",
                "real_mode_readiness_report",
                "benchmark_corpus_manifest",
                "benchmark_results",
                "acceptance_gate_results",
                "promotion_decision_report",
                "trust_signal_summary",
                "final_result",
                "run_summary",
            )},
            "adaptive_reasoning_summary": state.adaptive_reasoning_summary,
        },
        "run_summary": {
            "run_id": state.run_id,
            "artifact_paths": {k: k for k in (
                "hypotheses",
                "evidence_package",
                "synthesis",
                "critique",
                "evidence_gap_records",
                "followup_retrieval_results",
                "challenger_retrieval_results",
                "readjudication_deltas",
                "cross_run_memory_snapshot",
                "reused_prior_run_items",
                "carryover_unresolved_items",
                "cross_run_delta_summary",
                "research_agenda",
                "agenda_items",
                "agenda_priority_scores",
                "program_summary",
                "persistent_carryover_items",
                "top_priority_action_queue",
                "mode_capability_manifest",
                "adapter_contract_results",
                "structural_parity_report",
                "mode_quality_delta_report",
                "real_mode_readiness_report",
                "benchmark_corpus_manifest",
                "benchmark_results",
                "acceptance_gate_results",
                "promotion_decision_report",
                "trust_signal_summary",
                "final_result",
                "run_summary",
            )},
            "run_metadata": state.run_metadata,
            "generated_at_utc": "2026-03-27T00:00:00+00:00",
            "epistemic_scorecard": {
                "selected_hypothesis_id": state.hypotheses[0]["hypothesis_id"],
                "selected_claim_verdicts": [],
                "total_supported_claims": 0,
                "total_mixed_claims": 0,
                "total_unresolved_claims": 0,
                "total_unsupported_claims": 0,
                "strongest_supporting_evidence_ids": [],
                "strongest_contradicting_evidence_ids": [],
                "final_confidence_rationale": "test",
            },
            "adaptive_reasoning_summary": state.adaptive_reasoning_summary,
        },
    }
    validate_or_raise(payload)

    right = {**payload}
    right["evidence_gap_records"] = {"run_id": state.run_id, "records": payload["evidence_gap_records"]["records"][:1]}
    report = compare_runs_payload(payload, right)
    assert "evidence_gap_records" in report["changed_artifacts"]
