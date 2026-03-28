from __future__ import annotations

from services.orchestrator.experiment_registry import build_experiment_artifacts
from services.orchestrator.research_agenda import ACTION_SET, build_research_program_artifacts
from services.orchestrator.research_artifacts import compare_runs_payload, validate_or_raise

SCHEMA_VERSION = "2026-03-research-quality-v3-epistemic"


def _build_bundle() -> dict:
    generated = build_research_program_artifacts(
        run_id="run_h",
        selected_hypothesis_id="h1",
        selected_claim_ledger=[
            {
                "claim_id": "h1-c1",
                "hypothesis_id": "h1",
                "claim_text": "Treatment improves outcomes in high-risk cohorts",
                "verdict": "unresolved",
                "coverage_score": 0.2,
                "contradiction_severity": "major",
            },
            {
                "claim_id": "h1-c2",
                "hypothesis_id": "h1",
                "claim_text": "Mechanism runs through adherence",
                "verdict": "mixed",
                "coverage_score": 0.41,
                "contradiction_severity": "minor",
            },
        ],
        evidence_gap_records=[
            {
                "gap_id": "gap-1",
                "hypothesis_id": "h1",
                "claim_id": "h1-c1",
                "gap_type": "low_coverage",
                "description": "Coverage score below threshold",
                "priority": 70,
                "suggested_followup_query": "Independent evidence for high-risk subgroup",
                "suggested_challenger_query": "Contrary evidence for subgroup effect",
            }
        ],
        carryover_unresolved_items=[
            {
                "source_run_id": "run_prev",
                "prior_claim_id": "old-c1",
                "prior_claim_text": "Treatment improves outcomes in high-risk cohorts",
                "prior_verdict": "unresolved",
                "mapped_current_claim_id": "h1-c1",
                "mapped_current_verdict": "unresolved",
                "carryover_status": "remained_unresolved",
                "lineage": {"prior_claim_id": "old-c1", "current_claim_id": "h1-c1"},
            }
        ],
        reused_prior_run_items={
            "source_run_ids": ["run_prev"],
            "seed_hypotheses": [
                {
                    "source_run_id": "run_prev",
                    "hypothesis_id": "h2",
                    "statement": "No treatment effect under low adherence",
                    "reuse_type": "previously_rejected",
                }
            ],
        },
        prior_run_memory_snapshots=[
            {
                "run_id": "run_prev",
                "unresolved_claims": [
                    {
                        "claim_id": "old-c1",
                        "claim_text": "Treatment improves outcomes in high-risk cohorts",
                    }
                ],
                "evidence_gaps": [{"gap_type": "low_coverage"}],
            },
            {
                "run_id": "run_prev2",
                "unresolved_claims": [
                    {
                        "claim_id": "old-c1b",
                        "claim_text": "Treatment improves outcomes in high-risk cohorts",
                    }
                ],
                "evidence_gaps": [{"gap_type": "low_coverage"}],
            },
        ],
        adaptive_reasoning_summary={"stop_rules_fired": ["no_meaningful_new_evidence_added"]},
        hypothesis_ranking=[{"rank": 1, "hypothesis_id": "h1", "selected": True}],
        top_k=5,
    )
    for payload in generated.values():
        payload["artifact_schema_version"] = SCHEMA_VERSION

    base = {
        "hypotheses": {
            "run_id": "run_h",
            "artifact_schema_version": SCHEMA_VERSION,
            "selected_hypothesis_id": "h1",
            "ranking": [{"hypothesis_id": "h1"}],
            "hypotheses": [
                {
                    "hypothesis_id": "h1",
                    "statement": "s",
                    "rationale": "r",
                    "status": "candidate",
                    "support_score": 0.5,
                    "confidence": 0.5,
                    "contradiction_flag": False,
                    "coverage_gap": "medium",
                    "synthesis_v1": {},
                    "critique_v1": {},
                    "synthesis_v2": {},
                    "revision_notes": [],
                    "revision_applied": True,
                    "revision_improved_confidence": False,
                    "revision_remaining_gaps": [],
                    "final_support_score": 0.5,
                    "final_confidence": 0.5,
                    "final_contradiction_flag": True,
                    "revision_quality_signals": {},
                    "claim_ledger": [
                        {
                            "claim_id": "h1-c1",
                            "hypothesis_id": "h1",
                            "claim_text": "Treatment improves outcomes in high-risk cohorts",
                            "support_evidence_ids": [],
                            "contradicting_evidence_ids": [],
                            "neutral_evidence_ids": [],
                            "source_weighted_support": 0.0,
                            "source_weighted_contradiction": 0.0,
                            "evidence_balance": 0.0,
                            "coverage_score": 0.2,
                            "contradiction_severity": "major",
                            "verdict": "unresolved",
                            "confidence_explanation": "insufficient",
                        },
                        {
                            "claim_id": "h1-c2",
                            "hypothesis_id": "h1",
                            "claim_text": "Mechanism runs through adherence",
                            "support_evidence_ids": [],
                            "contradicting_evidence_ids": [],
                            "neutral_evidence_ids": [],
                            "source_weighted_support": 0.0,
                            "source_weighted_contradiction": 0.0,
                            "evidence_balance": 0.0,
                            "coverage_score": 0.41,
                            "contradiction_severity": "minor",
                            "verdict": "mixed",
                            "confidence_explanation": "mixed signal",
                        },
                    ],
                    "hypothesis_adjudication": {"verdict": "unresolved"},
                }
            ],
        },
        "evidence_package": {
            "run_id": "run_h",
            "artifact_schema_version": SCHEMA_VERSION,
            "retrieval_mode": "fallback",
            "retrieval_components": {},
            "per_hypothesis_evidence": [],
            "evidence": [
                {
                    "evidence_id": "e1",
                    "rank": 1,
                    "title": "t",
                    "snippet": "s",
                    "source": {"source_id": "src", "source_type": "report"},
                    "inclusion_reason": "r",
                    "ranking": {"score": 0.4},
                    "adaptive_provenance": {"stage": "initial", "gap_id": None, "claim_id": None},
                }
            ],
        },
        "synthesis": {
            "run_id": "run_h",
            "artifact_schema_version": SCHEMA_VERSION,
            "findings": [{"claim": "x", "evidence_ids": ["e1"], "confidence": 0.4}],
            "claims": [{}],
            "per_hypothesis_synthesis": [],
            "revision_stage": {"per_hypothesis_revision": []},
            "revision_quality_signals": [],
        },
        "critique": {
            "run_id": "run_h",
            "artifact_schema_version": SCHEMA_VERSION,
            "weaknesses": [],
            "uncertainty_flags": [],
            "missing_evidence": [],
            "low_confidence_claims": [],
            "contradictions": [],
            "per_hypothesis_critique": [],
            "revision_rescoring": [],
        },
        "evidence_gap_records": {"run_id": "run_h", "artifact_schema_version": SCHEMA_VERSION, "records": []},
        "followup_retrieval_results": {"run_id": "run_h", "artifact_schema_version": SCHEMA_VERSION, "results": []},
        "challenger_retrieval_results": {"run_id": "run_h", "artifact_schema_version": SCHEMA_VERSION, "results": []},
        "readjudication_deltas": {"run_id": "run_h", "artifact_schema_version": SCHEMA_VERSION, "deltas": []},
        "cross_run_memory_snapshot": {
            "run_id": "run_h",
            "artifact_schema_version": SCHEMA_VERSION,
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
            "run_id": "run_h",
            "artifact_schema_version": SCHEMA_VERSION,
            "source_run_ids": ["run_prev"],
            "seed_hypotheses": [],
            "watchlist_unresolved_claims": [],
            "seed_evidence_gaps": [],
            "proposed_followup_queries": [],
            "proposed_challenger_queries": [],
        },
        "carryover_unresolved_items": {"run_id": "run_h", "artifact_schema_version": SCHEMA_VERSION, "items": []},
        "cross_run_delta_summary": {
            "run_id": "run_h",
            "artifact_schema_version": SCHEMA_VERSION,
            "source_run_ids": ["run_prev"],
            "reused_hypotheses_count": 0,
            "reused_unresolved_claims_count": 0,
            "reused_followup_query_count": 0,
            "prior_vs_current_verdicts": {"prior": {}, "current": {}},
            "confidence_changes": [],
            "stop_reason_diff": {"removed": [], "added": []},
        },
        "mode_capability_manifest": {
            "run_id": "run_h",
            "artifact_schema_version": SCHEMA_VERSION,
            "mode_label": "fallback",
            "plane_modes": {},
            "capabilities": {},
        },
        "adapter_contract_results": {
            "run_id": "run_h",
            "artifact_schema_version": SCHEMA_VERSION,
            "overall_ok": True,
            "results": [],
        },
        "structural_parity_report": {
            "run_id": "run_h",
            "artifact_schema_version": SCHEMA_VERSION,
            "status": "ok",
            "required_artifacts": [],
            "missing_artifacts": [],
        },
        "mode_quality_delta_report": {
            "run_id": "run_h",
            "artifact_schema_version": SCHEMA_VERSION,
            "mode_label": "fallback",
            "deltas": [],
        },
        "real_mode_readiness_report": {
            "run_id": "run_h",
            "artifact_schema_version": SCHEMA_VERSION,
            "readiness": "fallback_only",
            "blockers": [],
            "checks": {},
        },
        "final_result": {
            "run_id": "run_h",
            "claims": [],
            "run_metadata": {},
            "selected_hypothesis_id": "h1",
            "selected_claim_ledger": [
                {
                    "claim_id": "h1-c1",
                    "hypothesis_id": "h1",
                    "claim_text": "Treatment improves outcomes in high-risk cohorts",
                    "support_evidence_ids": [],
                    "contradicting_evidence_ids": [],
                    "neutral_evidence_ids": [],
                    "source_weighted_support": 0.0,
                    "source_weighted_contradiction": 0.0,
                    "evidence_balance": 0.0,
                    "coverage_score": 0.2,
                    "contradiction_severity": "major",
                    "verdict": "unresolved",
                    "confidence_explanation": "insufficient",
                },
                {
                    "claim_id": "h1-c2",
                    "hypothesis_id": "h1",
                    "claim_text": "Mechanism runs through adherence",
                    "support_evidence_ids": [],
                    "contradicting_evidence_ids": [],
                    "neutral_evidence_ids": [],
                    "source_weighted_support": 0.0,
                    "source_weighted_contradiction": 0.0,
                    "evidence_balance": 0.0,
                    "coverage_score": 0.41,
                    "contradiction_severity": "minor",
                    "verdict": "mixed",
                    "confidence_explanation": "mixed signal",
                },
            ],
            "epistemic_scorecard": {
                "selected_hypothesis_id": "h1",
                "selected_claim_verdicts": [],
                "total_supported_claims": 0,
                "total_mixed_claims": 0,
                "total_unresolved_claims": 1,
                "total_unsupported_claims": 0,
                "strongest_supporting_evidence_ids": [],
                "strongest_contradicting_evidence_ids": [],
                "final_confidence_rationale": "r",
            },
            "hypothesis_ranking": [],
            "revision_quality_signals": [],
            "artifact_schema_versions": {k: SCHEMA_VERSION for k in (
                "hypotheses", "evidence_package", "synthesis", "critique", "evidence_gap_records", "followup_retrieval_results",
                "challenger_retrieval_results", "readjudication_deltas", "cross_run_memory_snapshot", "reused_prior_run_items",
                "carryover_unresolved_items", "cross_run_delta_summary", "research_agenda", "agenda_items", "agenda_priority_scores",
                "program_summary", "persistent_carryover_items", "top_priority_action_queue",
                "experiment_registry", "experiment_items", "claim_status_protocol", "upgrade_downgrade_rules",
                "experiment_queue", "experiment_program_summary", "mode_capability_manifest",
                "adapter_contract_results", "structural_parity_report", "mode_quality_delta_report",
                "real_mode_readiness_report", "benchmark_corpus_manifest", "benchmark_results",
                "acceptance_gate_results", "promotion_decision_report", "trust_signal_summary", "final_result", "run_summary"
            )},
            "adaptive_reasoning_summary": {},
        },
        "run_summary": {
            "run_id": "run_h",
            "run_metadata": {},
            "generated_at_utc": "2026-03-27T00:00:00+00:00",
            "artifact_paths": {k: k for k in (
                "hypotheses", "evidence_package", "synthesis", "critique", "evidence_gap_records", "followup_retrieval_results",
                "challenger_retrieval_results", "readjudication_deltas", "cross_run_memory_snapshot", "reused_prior_run_items",
                "carryover_unresolved_items", "cross_run_delta_summary", "research_agenda", "agenda_items", "agenda_priority_scores",
                "program_summary", "persistent_carryover_items", "top_priority_action_queue",
                "experiment_registry", "experiment_items", "claim_status_protocol", "upgrade_downgrade_rules",
                "experiment_queue", "experiment_program_summary", "mode_capability_manifest",
                "adapter_contract_results", "structural_parity_report", "mode_quality_delta_report",
                "real_mode_readiness_report", "benchmark_corpus_manifest", "benchmark_results",
                "acceptance_gate_results", "promotion_decision_report", "trust_signal_summary", "final_result", "run_summary"
            )},
            "epistemic_scorecard": {
                "selected_hypothesis_id": "h1",
                "selected_claim_verdicts": [],
                "total_supported_claims": 0,
                "total_mixed_claims": 0,
                "total_unresolved_claims": 1,
                "total_unsupported_claims": 0,
                "strongest_supporting_evidence_ids": [],
                "strongest_contradicting_evidence_ids": [],
                "final_confidence_rationale": "r",
            },
            "adaptive_reasoning_summary": {},
        },
        "benchmark_corpus_manifest": {
            "run_id": "run_h",
            "artifact_schema_version": SCHEMA_VERSION,
            "corpus_id": "phase2j",
            "cases": [
                {
                    "case_id": "case-1",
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
            "run_id": "run_h",
            "artifact_schema_version": SCHEMA_VERSION,
            "pass_rate": 1.0,
            "case_count": 1,
            "pass_count": 1,
            "case_results": [{"case_id": "case-1", "family": "reasoning_quality", "pass": True}],
            "family_summary": [{"family": "reasoning_quality", "pass_rate": 1.0}],
        },
        "acceptance_gate_results": {
            "run_id": "run_h",
            "artifact_schema_version": SCHEMA_VERSION,
            "all_passed": True,
            "failed_gate_ids": [],
            "gates": [
                {
                    "gate_id": "artifact_integrity_gate",
                    "pass": True,
                    "status": "pass",
                    "threshold": {"equals": 0},
                    "observed_value": 0,
                    "rationale": "ok",
                }
            ],
        },
        "promotion_decision_report": {
            "run_id": "run_h",
            "artifact_schema_version": SCHEMA_VERSION,
            "decision": "fallback_only_promotable",
            "evidence": {"failed_gate_ids": []},
            "justification": "all gates passed in fallback mode",
        },
        "trust_signal_summary": {
            "run_id": "run_h",
            "artifact_schema_version": SCHEMA_VERSION,
            "confidence_discipline_score": 1.0,
            "contradiction_handling_score": 1.0,
            "unresolved_item_discipline_score": 1.0,
            "agenda_quality_score": 1.0,
            "mode_parity_confidence": 1.0,
            "benchmark_reliability_summary": {"pass_rate": 1.0},
        },
    }
    experiment_artifacts = build_experiment_artifacts(
        run_id="run_h",
        selected_claim_ledger=base["final_result"]["selected_claim_ledger"],
        evidence_gap_records=[],
        carryover_unresolved_items=[],
        reused_prior_run_items={"source_run_ids": ["run_prev"]},
        prior_run_memory_snapshots=[],
        agenda_items=generated["agenda_items"]["items"],
        benchmark_results={},
        acceptance_gate_results={},
        top_k=5,
    )
    for payload in experiment_artifacts.values():
        payload["artifact_schema_version"] = SCHEMA_VERSION
    base.update(experiment_artifacts)
    base.update(generated)
    return base


def test_agenda_generation_priority_and_actions_are_bounded() -> None:
    artifacts = _build_bundle()
    items = artifacts["agenda_items"]["items"]
    assert items
    assert all(item["recommended_next_action"] in ACTION_SET for item in items)
    assert any(item["item_type"] in {"persistent_open_problem", "repeated_low_coverage_gap"} for item in items)
    top_queue = artifacts["top_priority_action_queue"]["queue"]
    assert top_queue
    assert len(top_queue) <= 5


def test_agenda_bundle_validates_with_cross_artifact_consistency() -> None:
    artifacts = _build_bundle()
    validate_or_raise(artifacts)


def test_compare_runs_surfaces_agenda_changes() -> None:
    left = _build_bundle()
    right = _build_bundle()
    target_id = right["agenda_items"]["items"][0]["agenda_item_id"]
    for row in right["agenda_items"]["items"]:
        if row["agenda_item_id"] == target_id:
            row["priority_score"] = float(row["priority_score"]) + 0.05
            row["recommended_next_action"] = (
                "defer_insufficient_signal"
                if row["recommended_next_action"] != "defer_insufficient_signal"
                else "mark_persistently_unresolved"
            )
            break
    report = compare_runs_payload(left, right)
    assert "agenda_items" in report["changed_artifacts"]
    assert report["highlights"]["agenda_items"]["priority_changes"]
    assert report["highlights"]["agenda_items"]["action_changes"]
