from __future__ import annotations

from services.orchestrator.adjudication import adjudicate_claim_ledger, build_epistemic_scorecard
from services.orchestrator.nodes import analyst, critic, planner, retriever, reviser, selector
from services.orchestrator.research_artifacts import validate_or_raise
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
        if "alternative contextual assumptions" in query:
            scores = [0.1, 0.18, 0.22]
        elif "mediating mechanisms" in query:
            scores = [0.45, 0.42, 0.39]
        else:
            scores = [0.81, 0.72, 0.66]
        packets = []
        for idx, score in enumerate(scores, start=1):
            evidence_text = (
                f"Irrelevant archival note {idx} with no lexical overlap."
                if "alternative contextual assumptions" in query
                else f"Evidence text {idx} for {query}"
            )
            packets.append(
                EvidencePacket(
                    evidence_id=f"e_{idx}_{abs(hash(query)) % 1000}",
                    source_type="doc",
                    source_id=f"doc_{idx}",
                    title=f"Doc {idx}",
                    locator={"chunk": idx},
                    text=evidence_text,
                    score=score,
                    retrieval_mode="fallback",
                    timestamp_ingested="2026-03-26T00:00:00+00:00",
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
    state = RunState(run_id="run_wave2", user_query="What is the causal impact of treatment on outcomes?")
    state.run_metadata = {"artifact_schema_version": "2026-03-research-quality-v3-epistemic"}
    return state


def _run_revision_path() -> RunState:
    state = planner.run(_state(), memory={"notes": []}, tracer=_Tracer())
    state = retriever.run(state, _RetrievalClient(), _GraphClient(), tracer=_Tracer())
    state = analyst.run(state)
    state = critic.run(state)
    state = reviser.run(state)
    return state


def test_multi_hypothesis_generation_shape() -> None:
    state = planner.run(_state(), memory={"notes": []}, tracer=_Tracer())
    assert len(state.hypotheses) == 3


def test_evidence_scoring_and_contradiction_behavior() -> None:
    state = planner.run(_state(), memory={"notes": []}, tracer=_Tracer())
    state = retriever.run(state, _RetrievalClient(), _GraphClient(), tracer=_Tracer())
    by_statement = {hyp["statement"]: hyp for hyp in state.hypotheses}
    assert by_statement[state.user_query]["evidence_score"] > 0.6
    assert by_statement[state.user_query]["contradiction_flag"] is False
    alt = by_statement[f"{state.user_query} under alternative contextual assumptions"]
    assert alt["evidence_score"] < 0.25
    assert alt["contradiction_flag"] is True


def test_hypothesis_selection_behavior() -> None:
    state = _run_revision_path()
    state = selector.run(state)
    assert state.selected_hypothesis_id
    assert state.hypothesis_ranking[0]["selected"] is True
    assert state.hypothesis_ranking[0]["hypothesis_id"] == state.selected_hypothesis_id
    assert "final_support_score" in state.hypothesis_ranking[0]
    assert "hypothesis_adjudication" in state.hypothesis_ranking[0]


def test_revision_rescoring_fields_are_populated() -> None:
    state = _run_revision_path()
    for hypothesis in state.hypotheses:
        assert "claim_ledger" in hypothesis
        assert "hypothesis_adjudication" in hypothesis
        assert isinstance(hypothesis["claim_ledger"], list)
    assert state.synthesis_output["revision_stage"]["enabled"] is True
    assert isinstance(state.critique_output["revision_rescoring"], list)


def test_selector_uses_revised_scores_over_first_pass_scores() -> None:
    state = _run_revision_path()
    first, second = state.hypotheses[0], state.hypotheses[1]
    first["final_support_score"] = 0.2
    second["final_support_score"] = 0.8
    second["final_confidence"] = 0.8
    first["final_confidence"] = 0.2
    state = selector.run(state)
    assert state.selected_hypothesis_id == second["hypothesis_id"]
    assert state.candidate_claims[0].confidence == second["final_confidence"]


def test_per_hypothesis_artifacts_validate() -> None:
    evidence = [
        {
            "evidence_id": "e1",
            "rank": 1,
            "title": "Doc 1",
            "snippet": "Treatment improves outcomes.",
            "source": {"source_id": "s1", "source_type": "doc"},
            "inclusion_reason": "reason",
            "ranking": {"score": 0.8},
            "adaptive_provenance": {"stage": "initial", "gap_id": None, "hypothesis_id": None, "claim_id": None},
        }
    ]
    claim_ledger = adjudicate_claim_ledger(
        hypothesis_id="h1",
        claims=["Treatment improves outcomes"],
        evidence_items=evidence,
        hypothesis_evidence_ids=["e1"],
    )
    scorecard = build_epistemic_scorecard(selected_hypothesis_id="h1", selected_claim_ledger=claim_ledger)

    payload = {
        "hypotheses": {
            "run_id": "run_wave2",
            "artifact_schema_version": "2026-03-research-quality-v3-epistemic",
            "hypotheses": [
                {
                    "hypothesis_id": "h1",
                    "statement": "Treatment improves outcomes",
                    "rationale": "Primary framing",
                    "status": "supported",
                    "support_score": 0.8,
                    "confidence": 0.75,
                    "contradiction_flag": False,
                    "coverage_gap": "low",
                    "synthesis_v1": {"hypothesis_id": "h1", "claims": ["c1"], "findings": [], "open_questions": [], "confidence": 0.7},
                    "critique_v1": {
                        "hypothesis_id": "h1",
                        "weaknesses": [],
                        "missing_evidence": [],
                        "contradictions": [],
                        "uncertainty_flags": [],
                        "revision_recommendations": [],
                    },
                    "synthesis_v2": {"hypothesis_id": "h1", "revised_claims": ["c1"], "remaining_gaps": [], "confidence": 0.72},
                    "revision_notes": [],
                    "revision_applied": True,
                    "revision_improved_confidence": True,
                    "revision_remaining_gaps": [],
                    "final_support_score": 0.82,
                    "final_confidence": 0.78,
                    "final_contradiction_flag": False,
                    "revision_quality_signals": {"unresolved_issues_v1": 1, "unresolved_issues_v2": 0},
                    "claim_ledger": claim_ledger,
                    "hypothesis_adjudication": {
                        "claims_total": 1,
                        "verdict_counts": {"supported": 1, "mixed": 0, "unresolved": 0, "unsupported": 0},
                        "source_weighted_support": claim_ledger[0]["source_weighted_support"],
                        "source_weighted_contradiction": claim_ledger[0]["source_weighted_contradiction"],
                        "evidence_balance": claim_ledger[0]["evidence_balance"],
                        "coverage_score": claim_ledger[0]["coverage_score"],
                        "contradiction_severity": claim_ledger[0]["contradiction_severity"],
                        "verdict": claim_ledger[0]["verdict"],
                    },
                }
            ],
            "ranking": [{"hypothesis_id": "h1", "rank": 1}],
            "selected_hypothesis_id": "h1",
        },
        "evidence_package": {
            "run_id": "run_wave2",
            "artifact_schema_version": "2026-03-research-quality-v3-epistemic",
            "retrieval_mode": "fallback",
            "retrieval_components": {},
            "per_hypothesis_evidence": [
                {
                    "hypothesis_id": "h1",
                    "statement": "Treatment improves outcomes",
                    "evidence_score": 0.8,
                    "confidence": 0.75,
                    "contradiction_flag": False,
                    "coverage_gap": "low",
                    "evidence_refs": [{"evidence_id": "e1", "rank": 1, "score": 0.8}],
                }
            ],
            "evidence": evidence,
        },
        "synthesis": {
            "run_id": "run_wave2",
            "artifact_schema_version": "2026-03-research-quality-v3-epistemic",
            "findings": [{"claim": "A", "evidence_ids": ["e1"], "confidence": 0.7}],
            "per_hypothesis_synthesis": [
                {"hypothesis_id": "h1", "findings": [], "claims": [], "open_questions": [], "confidence": 0.7}
            ],
            "revision_stage": {
                "enabled": True,
                "per_hypothesis_revision": [{
                    "hypothesis_id": "h1",
                    "claim_ledger": claim_ledger,
                    "adjudication": {"verdict": claim_ledger[0]["verdict"]},
                }],
            },
            "revision_quality_signals": [{"hypothesis_id": "h1", "unresolved_issues_v1": 1, "unresolved_issues_v2": 0}],
            "claims": [{"claim_id": "c1"}],
        },
        "critique": {
            "run_id": "run_wave2",
            "artifact_schema_version": "2026-03-research-quality-v3-epistemic",
            "weaknesses": [],
            "uncertainty_flags": [],
            "missing_evidence": [],
            "low_confidence_claims": [],
            "contradictions": [],
            "per_hypothesis_critique": [
                {
                    "hypothesis_id": "h1",
                    "weaknesses": [],
                    "missing_evidence": [],
                    "contradictions": [],
                    "uncertainty_flags": [],
                    "revision_recommendations": [],
                }
            ],
            "revision_rescoring": [
                {
                    "hypothesis_id": "h1",
                    "revision_applied": True,
                    "final_support_score": 0.82,
                    "final_confidence": 0.78,
                    "final_contradiction_flag": False,
                }
            ],
        },
        "evidence_gap_records": {
            "run_id": "run_wave2",
            "artifact_schema_version": "2026-03-research-quality-v3-epistemic",
            "records": [],
        },
        "followup_retrieval_results": {
            "run_id": "run_wave2",
            "artifact_schema_version": "2026-03-research-quality-v3-epistemic",
            "results": [],
        },
        "challenger_retrieval_results": {
            "run_id": "run_wave2",
            "artifact_schema_version": "2026-03-research-quality-v3-epistemic",
            "results": [],
        },
        "readjudication_deltas": {
            "run_id": "run_wave2",
            "artifact_schema_version": "2026-03-research-quality-v3-epistemic",
            "deltas": [],
        },
        "cross_run_memory_snapshot": {
            "run_id": "run_wave2",
            "artifact_schema_version": "2026-03-research-quality-v3-epistemic",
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
            "run_id": "run_wave2",
            "artifact_schema_version": "2026-03-research-quality-v3-epistemic",
            "source_run_ids": [],
            "seed_hypotheses": [],
            "watchlist_unresolved_claims": [],
            "seed_evidence_gaps": [],
            "proposed_followup_queries": [],
            "proposed_challenger_queries": [],
        },
        "carryover_unresolved_items": {
            "run_id": "run_wave2",
            "artifact_schema_version": "2026-03-research-quality-v3-epistemic",
            "items": [],
        },
        "cross_run_delta_summary": {
            "run_id": "run_wave2",
            "artifact_schema_version": "2026-03-research-quality-v3-epistemic",
            "source_run_ids": [],
            "reused_hypotheses_count": 0,
            "reused_unresolved_claims_count": 0,
            "reused_followup_query_count": 0,
            "prior_vs_current_verdicts": {"prior": {}, "current": {}},
            "confidence_changes": [],
            "stop_reason_diff": {"removed": [], "added": []},
        },
        "research_agenda": {
            "run_id": "run_wave2",
            "artifact_schema_version": "2026-03-research-quality-v3-epistemic",
            "source_run_ids": ["run_wave2"],
            "agenda_item_ids": [],
            "top_priority_action_queue": [],
        },
        "agenda_items": {"run_id": "run_wave2", "artifact_schema_version": "2026-03-research-quality-v3-epistemic", "items": []},
        "agenda_priority_scores": {
            "run_id": "run_wave2",
            "artifact_schema_version": "2026-03-research-quality-v3-epistemic",
            "scores": [],
        },
        "program_summary": {
            "run_id": "run_wave2",
            "artifact_schema_version": "2026-03-research-quality-v3-epistemic",
            "what_matters_most_next": [],
            "likely_receive_another_run": [],
            "should_be_deferred": [],
            "unresolved_across_multiple_runs": [],
            "action_queue": [],
        },
        "persistent_carryover_items": {
            "run_id": "run_wave2",
            "artifact_schema_version": "2026-03-research-quality-v3-epistemic",
            "items": [],
        },
        "top_priority_action_queue": {
            "run_id": "run_wave2",
            "artifact_schema_version": "2026-03-research-quality-v3-epistemic",
            "queue": [],
        },
        "mode_capability_manifest": {
            "run_id": "run_wave2",
            "artifact_schema_version": "2026-03-research-quality-v3-epistemic",
            "mode_label": "fallback",
            "plane_modes": {},
            "capabilities": {},
        },
        "adapter_contract_results": {
            "run_id": "run_wave2",
            "artifact_schema_version": "2026-03-research-quality-v3-epistemic",
            "overall_ok": True,
            "results": [],
        },
        "structural_parity_report": {
            "run_id": "run_wave2",
            "artifact_schema_version": "2026-03-research-quality-v3-epistemic",
            "status": "ok",
            "required_artifacts": [],
            "missing_artifacts": [],
        },
        "mode_quality_delta_report": {
            "run_id": "run_wave2",
            "artifact_schema_version": "2026-03-research-quality-v3-epistemic",
            "mode_label": "fallback",
            "deltas": [],
        },
        "real_mode_readiness_report": {
            "run_id": "run_wave2",
            "artifact_schema_version": "2026-03-research-quality-v3-epistemic",
            "readiness": "fallback_only",
            "blockers": [],
            "checks": {},
        },
        "final_result": {
            "run_id": "run_wave2",
            "claims": [],
            "run_metadata": {},
            "selected_hypothesis_id": "h1",
            "selected_claim_ledger": claim_ledger,
            "epistemic_scorecard": scorecard,
            "hypothesis_ranking": [{"hypothesis_id": "h1"}],
            "revision_quality_signals": [{"hypothesis_id": "h1", "unresolved_issues_v1": 1, "unresolved_issues_v2": 0}],
            "adaptive_reasoning_summary": {},
            "artifact_schema_versions": {
                "hypotheses": "2026-03-research-quality-v3-epistemic",
                "evidence_package": "2026-03-research-quality-v3-epistemic",
                "synthesis": "2026-03-research-quality-v3-epistemic",
                "critique": "2026-03-research-quality-v3-epistemic",
                "evidence_gap_records": "2026-03-research-quality-v3-epistemic",
                "followup_retrieval_results": "2026-03-research-quality-v3-epistemic",
                "challenger_retrieval_results": "2026-03-research-quality-v3-epistemic",
                "readjudication_deltas": "2026-03-research-quality-v3-epistemic",
                "cross_run_memory_snapshot": "2026-03-research-quality-v3-epistemic",
                "reused_prior_run_items": "2026-03-research-quality-v3-epistemic",
                "carryover_unresolved_items": "2026-03-research-quality-v3-epistemic",
                "cross_run_delta_summary": "2026-03-research-quality-v3-epistemic",
                "research_agenda": "2026-03-research-quality-v3-epistemic",
                "agenda_items": "2026-03-research-quality-v3-epistemic",
                "agenda_priority_scores": "2026-03-research-quality-v3-epistemic",
                "program_summary": "2026-03-research-quality-v3-epistemic",
                    "persistent_carryover_items": "2026-03-research-quality-v3-epistemic",
                    "top_priority_action_queue": "2026-03-research-quality-v3-epistemic",
                    "mode_capability_manifest": "2026-03-research-quality-v3-epistemic",
                    "adapter_contract_results": "2026-03-research-quality-v3-epistemic",
                    "structural_parity_report": "2026-03-research-quality-v3-epistemic",
                    "mode_quality_delta_report": "2026-03-research-quality-v3-epistemic",
                    "real_mode_readiness_report": "2026-03-research-quality-v3-epistemic",
                    "final_result": "2026-03-research-quality-v3-epistemic",
                    "run_summary": "2026-03-research-quality-v3-epistemic",
                },
        },
        "run_summary": {
            "run_id": "run_wave2",
            "artifact_paths": {
                "hypotheses": "h",
                "evidence_package": "e",
                "synthesis": "s",
                "critique": "c",
                "evidence_gap_records": "g",
                "followup_retrieval_results": "fu",
                "challenger_retrieval_results": "ch",
                "readjudication_deltas": "rd",
                "cross_run_memory_snapshot": "crms",
                "reused_prior_run_items": "rpri",
                "carryover_unresolved_items": "cui",
                "cross_run_delta_summary": "crds",
                "research_agenda": "ra",
                "agenda_items": "ai",
                "agenda_priority_scores": "aps",
                "program_summary": "ps",
                "persistent_carryover_items": "pci",
                "top_priority_action_queue": "tpaq",
                "mode_capability_manifest": "mcm",
                "adapter_contract_results": "acr",
                "structural_parity_report": "spr",
                "mode_quality_delta_report": "mqd",
                "real_mode_readiness_report": "rmr",
                "final_result": "f",
                "run_summary": "r",
            },
            "run_metadata": {},
            "generated_at_utc": "2026-03-26T00:00:00+00:00",
            "epistemic_scorecard": scorecard,
            "adaptive_reasoning_summary": {},
        },
    }
    validate_or_raise(payload)
