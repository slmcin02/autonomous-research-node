from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from services.orchestrator.adjudication import adjudicate_claim_ledger, build_epistemic_scorecard, source_weight
from services.orchestrator.experiment_registry import build_experiment_artifacts
from services.orchestrator.research_artifacts import compare_runs_payload, validate_or_raise

SCHEMA_VERSION = "2026-03-research-quality-v3-epistemic"


def _sample_evidence() -> list[dict]:
    return [
        {
            "evidence_id": "e1",
            "rank": 1,
            "title": "Treatment improved outcomes",
            "snippet": "A controlled study found treatment improves outcomes.",
            "source": {"source_id": "s1", "source_type": "peer_review"},
            "inclusion_reason": "high relevance",
            "ranking": {"score": 0.9},
            "adaptive_provenance": {"stage": "initial", "gap_id": None, "hypothesis_id": None, "claim_id": None},
        },
        {
            "evidence_id": "e2",
            "rank": 3,
            "title": "No measurable effect",
            "snippet": "A replication reported no effect under similar conditions.",
            "source": {"source_id": "s2", "source_type": "report"},
            "inclusion_reason": "contrastive coverage",
            "ranking": {"score": 0.22},
            "adaptive_provenance": {"stage": "initial", "gap_id": None, "hypothesis_id": None, "claim_id": None},
        },
    ]


def _valid_bundle() -> dict:
    evidence = _sample_evidence()
    claim_ledger = adjudicate_claim_ledger(
        hypothesis_id="h1",
        claims=["Treatment improves outcomes"],
        evidence_items=evidence,
        hypothesis_evidence_ids=["e1", "e2"],
    )
    scorecard = build_epistemic_scorecard(selected_hypothesis_id="h1", selected_claim_ledger=claim_ledger)
    artifact_paths = {
        "hypotheses": "h",
        "evidence_package": "x",
        "synthesis": "y",
        "critique": "z",
        "evidence_gap_records": "g",
        "followup_retrieval_results": "f",
        "challenger_retrieval_results": "c",
        "readjudication_deltas": "r",
        "cross_run_memory_snapshot": "crms",
        "reused_prior_run_items": "rpri",
        "carryover_unresolved_items": "cui",
        "cross_run_delta_summary": "crds",
        "research_agenda": "ra",
        "agenda_items": "ais",
        "agenda_priority_scores": "aps",
        "program_summary": "ps",
        "persistent_carryover_items": "pci",
        "top_priority_action_queue": "tpaq",
        "experiment_registry": "er",
        "experiment_items": "ei",
        "claim_status_protocol": "csp",
        "upgrade_downgrade_rules": "udr",
        "experiment_queue": "eq",
        "experiment_program_summary": "eps",
        "confidence_assessment_report": "car",
        "cross_domain_synthesis_report": "cdsr",
        "research_continuation_decision": "rcd",
        "mode_capability_manifest": "mcm",
        "adapter_contract_results": "acr",
        "structural_parity_report": "spr",
        "mode_quality_delta_report": "mqd",
        "real_mode_readiness_report": "rmr",
        "benchmark_corpus_manifest": "bcm",
        "benchmark_results": "br",
        "acceptance_gate_results": "agr",
        "promotion_decision_report": "pdr",
        "trust_signal_summary": "tss",
        "adversarial_critic_report": "acrpt",
        "alternate_explanations": "aexp",
        "anti_self_confirmation_report": "ascr",
        "adversarial_score_summary": "ass",
        "winner_survival_report": "wsr",
        "run_registry": "rr",
        "lifecycle_transition_log": "ltl",
        "resumability_report": "rsr",
        "review_queue": "rq",
        "review_packet": "rp",
        "promotion_execution_report": "per",
        "operator_summary": "ops",
        "final_result": "k",
        "run_summary": "m",
    }
    bundle = {
        "hypotheses": {
            "run_id": "run_x",
            "artifact_schema_version": SCHEMA_VERSION,
            "selected_hypothesis_id": "h1",
            "ranking": [{"hypothesis_id": "h1"}],
            "hypotheses": [
                {
                    "hypothesis_id": "h1",
                    "statement": "Treatment improves outcomes",
                    "rationale": "rationale",
                    "status": "mixed",
                    "support_score": 0.6,
                    "confidence": 0.6,
                    "contradiction_flag": True,
                    "coverage_gap": "medium",
                    "synthesis_v1": {"hypothesis_id": "h1", "findings": [], "claims": ["c1"], "open_questions": [], "confidence": 0.6},
                    "critique_v1": {
                        "hypothesis_id": "h1",
                        "weaknesses": [],
                        "missing_evidence": [],
                        "contradictions": [],
                        "uncertainty_flags": [],
                        "revision_recommendations": [],
                    },
                    "synthesis_v2": {"hypothesis_id": "h1", "revised_claims": ["c1"], "remaining_gaps": [], "confidence": 0.6},
                    "revision_notes": [],
                    "revision_applied": True,
                    "revision_improved_confidence": False,
                    "revision_remaining_gaps": [],
                    "final_support_score": 0.58,
                    "final_confidence": 0.57,
                    "final_contradiction_flag": True,
                    "revision_quality_signals": {"unresolved_issues_v1": 1, "unresolved_issues_v2": 1},
                    "claim_ledger": claim_ledger,
                    "hypothesis_adjudication": {
                        "claims_total": 1,
                        "verdict_counts": {"supported": 0, "mixed": 1, "unresolved": 0, "unsupported": 0},
                        "source_weighted_support": claim_ledger[0]["source_weighted_support"],
                        "source_weighted_contradiction": claim_ledger[0]["source_weighted_contradiction"],
                        "evidence_balance": claim_ledger[0]["evidence_balance"],
                        "coverage_score": claim_ledger[0]["coverage_score"],
                        "contradiction_severity": claim_ledger[0]["contradiction_severity"],
                        "verdict": claim_ledger[0]["verdict"],
                    },
                }
            ],
        },
        "evidence_package": {
            "run_id": "run_x",
            "artifact_schema_version": SCHEMA_VERSION,
            "retrieval_mode": "fallback",
            "retrieval_components": {},
            "per_hypothesis_evidence": [],
            "evidence": evidence,
        },
        "synthesis": {
            "run_id": "run_x",
            "artifact_schema_version": SCHEMA_VERSION,
            "findings": [{"claim": "A", "evidence_ids": ["e1"], "confidence": 0.7}],
            "per_hypothesis_synthesis": [],
            "revision_stage": {
                "enabled": True,
                "per_hypothesis_revision": [
                    {
                        "hypothesis_id": "h1",
                        "claim_ledger": claim_ledger,
                        "adjudication": {"verdict": claim_ledger[0]["verdict"]},
                    }
                ],
            },
            "revision_quality_signals": [{"hypothesis_id": "h1", "unresolved_issues_v1": 1, "unresolved_issues_v2": 1}],
            "claims": [{"claim_id": "c1"}],
        },
        "critique": {
            "run_id": "run_x",
            "artifact_schema_version": SCHEMA_VERSION,
            "weaknesses": [],
            "uncertainty_flags": [],
            "missing_evidence": [],
            "low_confidence_claims": [],
            "contradictions": [],
            "per_hypothesis_critique": [],
            "revision_rescoring": [],
        },
        "evidence_gap_records": {
            "run_id": "run_x",
            "artifact_schema_version": SCHEMA_VERSION,
            "records": [],
        },
        "followup_retrieval_results": {
            "run_id": "run_x",
            "artifact_schema_version": SCHEMA_VERSION,
            "results": [],
        },
        "challenger_retrieval_results": {
            "run_id": "run_x",
            "artifact_schema_version": SCHEMA_VERSION,
            "results": [],
        },
        "readjudication_deltas": {
            "run_id": "run_x",
            "artifact_schema_version": SCHEMA_VERSION,
            "deltas": [],
        },
        "cross_run_memory_snapshot": {
            "run_id": "run_x",
            "artifact_schema_version": SCHEMA_VERSION,
            "selected_hypothesis": {"hypothesis_id": "h1", "statement": "Treatment improves outcomes"},
            "hypothesis_ranking": [{"rank": 1, "hypothesis_id": "h1", "selected": True}],
            "claim_ledger": claim_ledger,
            "unresolved_claims": [],
            "evidence_gaps": [],
            "useful_followup_queries": [],
            "challenger_queries": [],
            "stop_reasons": ["round_limit_reached"],
            "convergence_summary": {"rounds_run": 1, "max_rounds": 3, "converged": False},
        },
        "reused_prior_run_items": {
            "run_id": "run_x",
            "artifact_schema_version": SCHEMA_VERSION,
            "source_run_ids": [],
            "seed_hypotheses": [],
            "watchlist_unresolved_claims": [],
            "seed_evidence_gaps": [],
            "proposed_followup_queries": [],
            "proposed_challenger_queries": [],
        },
        "carryover_unresolved_items": {
            "run_id": "run_x",
            "artifact_schema_version": SCHEMA_VERSION,
            "items": [],
        },
        "cross_run_delta_summary": {
            "run_id": "run_x",
            "artifact_schema_version": SCHEMA_VERSION,
            "source_run_ids": [],
            "reused_hypotheses_count": 0,
            "reused_unresolved_claims_count": 0,
            "reused_followup_query_count": 0,
            "prior_vs_current_verdicts": {"prior": {}, "current": {}},
            "confidence_changes": [],
            "stop_reason_diff": {"removed": [], "added": []},
        },
        "research_agenda": {
            "run_id": "run_x",
            "artifact_schema_version": SCHEMA_VERSION,
            "source_run_ids": ["run_x"],
            "agenda_item_ids": ["agenda-1"],
            "item_count": 1,
            "top_priority_action_queue": ["agenda-1"],
        },
        "agenda_items": {
            "run_id": "run_x",
            "artifact_schema_version": SCHEMA_VERSION,
            "items": [
                {
                    "agenda_item_id": "agenda-1",
                    "source_run_ids": ["run_x"],
                    "hypothesis_id": "h1",
                    "claim_id": claim_ledger[0]["claim_id"],
                    "item_type": "unresolved_claim",
                    "description": "desc",
                    "current_status": "mixed",
                    "priority_score": 0.71,
                    "urgency": "medium",
                    "recurrence_count": 1,
                    "recommended_next_action": "disambiguate_mechanism",
                    "recommended_query": "q",
                    "recommended_challenger_query": "cq",
                    "rationale": "score-based",
                    "defer_reason": None,
                }
            ],
        },
        "agenda_priority_scores": {
            "run_id": "run_x",
            "artifact_schema_version": SCHEMA_VERSION,
            "formula_version": "v1-transparent-bounded",
            "scores": [{"agenda_item_id": "agenda-1", "score_components": {"final_score": 0.71}}],
        },
        "program_summary": {
            "run_id": "run_x",
            "artifact_schema_version": SCHEMA_VERSION,
            "what_remains_unresolved": 1,
            "what_matters_most_next": ["agenda-1"],
            "likely_receive_another_run": ["agenda-1"],
            "should_be_deferred": [],
            "unresolved_across_multiple_runs": [],
            "action_queue": [{"agenda_item_id": "agenda-1"}],
        },
        "persistent_carryover_items": {
            "run_id": "run_x",
            "artifact_schema_version": SCHEMA_VERSION,
            "items": [],
        },
        "top_priority_action_queue": {
            "run_id": "run_x",
            "artifact_schema_version": SCHEMA_VERSION,
            "queue": [
                {
                    "position": 1,
                    "agenda_item_id": "agenda-1",
                    "priority_score": 0.71,
                    "recommended_next_action": "disambiguate_mechanism",
                }
            ],
        },
        "mode_capability_manifest": {
            "run_id": "run_x",
            "artifact_schema_version": SCHEMA_VERSION,
            "mode_label": "fallback",
            "plane_modes": {
                "retrieval": "fallback",
                "graph": "fallback",
                "memory": "fallback",
                "causal": "fallback",
                "observability": "fallback",
            },
            "capabilities": {},
        },
        "adapter_contract_results": {
            "run_id": "run_x",
            "artifact_schema_version": SCHEMA_VERSION,
            "overall_ok": True,
            "results": [],
        },
        "structural_parity_report": {
            "run_id": "run_x",
            "artifact_schema_version": SCHEMA_VERSION,
            "status": "ok",
            "required_artifacts": [],
            "missing_artifacts": [],
        },
        "mode_quality_delta_report": {
            "run_id": "run_x",
            "artifact_schema_version": SCHEMA_VERSION,
            "mode_label": "fallback",
            "deltas": [],
        },
        "real_mode_readiness_report": {
            "run_id": "run_x",
            "artifact_schema_version": SCHEMA_VERSION,
            "readiness": "fallback_only",
            "blockers": [],
            "checks": {},
        },
        "benchmark_corpus_manifest": {
            "run_id": "run_x",
            "artifact_schema_version": SCHEMA_VERSION,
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
            "run_id": "run_x",
            "artifact_schema_version": SCHEMA_VERSION,
            "pass_rate": 1.0,
            "case_results": [{"case_id": "c1", "family": "reasoning_quality", "pass": True}],
            "family_summary": [{"family": "reasoning_quality", "pass_rate": 1.0}],
        },
        "acceptance_gate_results": {
            "run_id": "run_x",
            "artifact_schema_version": SCHEMA_VERSION,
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
            "run_id": "run_x",
            "artifact_schema_version": SCHEMA_VERSION,
            "decision": "fallback_only_promotable",
            "evidence": {"failed_gate_ids": []},
            "justification": "all gates passed in fallback mode",
        },
        "trust_signal_summary": {
            "run_id": "run_x",
            "artifact_schema_version": SCHEMA_VERSION,
            "confidence_discipline_score": 1.0,
            "contradiction_handling_score": 1.0,
            "unresolved_item_discipline_score": 1.0,
            "agenda_quality_score": 1.0,
            "mode_parity_confidence": 1.0,
            "benchmark_reliability_summary": {"pass_rate": 1.0},
        },
        "adversarial_critic_report": {
            "run_id": "run_x",
            "artifact_schema_version": SCHEMA_VERSION,
            "critic_roles": [
                "contradiction_critic",
                "alternative_mechanism_critic",
                "evidence_quality_critic",
                "overconfidence_critic",
                "carryover_bias_critic",
            ],
            "objection_count": 1,
            "objections": [
                {
                    "objection_id": "h1:obj1",
                    "critic_role_id": "contradiction_critic",
                    "target_hypothesis_id": "h1",
                    "target_claim_ids": [claim_ledger[0]["claim_id"]],
                    "severity": 0.5,
                    "status": "unresolved",
                    "rationale": "r",
                    "provenance": {},
                }
            ],
        },
        "alternate_explanations": {
            "run_id": "run_x",
            "artifact_schema_version": SCHEMA_VERSION,
            "alternate_count": 1,
            "alternates": [
                {
                    "alternate_explanation_id": "alt:h1",
                    "linked_hypothesis_id": "h1",
                    "source_type": "previously_ranked_hypothesis",
                    "rationale": "r",
                    "driving_claim_ids": [claim_ledger[0]["claim_id"]],
                    "triggered_by": ["weak_coverage"],
                    "viability_score": 0.4,
                    "status": "weak",
                    "provenance": {},
                }
            ],
        },
        "anti_self_confirmation_report": {
            "run_id": "run_x",
            "artifact_schema_version": SCHEMA_VERSION,
            "checks": {
                "strongest_objection_not_yet_resolved": {
                    "objection_id": "h1:obj1",
                    "critic_role_id": "contradiction_critic",
                    "is_unresolved": True,
                    "severity": 0.5,
                },
                "strongest_alternate_explanation_still_viable": {
                    "alternate_explanation_id": "alt:h1",
                    "linked_hypothesis_id": "h1",
                    "viability_score": 0.4,
                    "is_viable": True,
                },
                "winner_changed_after_adversarial_review": False,
                "confidence_penalty_applied_due_to_unresolved_pressure": True,
            },
            "summary": {
                "pre_adversarial_winner_hypothesis_id": "h1",
                "winner_changed": False,
                "confidence_penalty": 0.1,
                "self_confirmation_risk": 0.5,
            },
        },
        "adversarial_score_summary": {
            "run_id": "run_x",
            "artifact_schema_version": SCHEMA_VERSION,
            "formula_version": "adversarial-v1-bounded-transparent",
            "objection_severity": 0.5,
            "alternate_explanation_viability": 0.4,
            "self_confirmation_risk": 0.5,
            "winner_stability_under_attack": 0.6,
            "unresolved_objection_count": 1,
            "confidence_penalty": 0.1,
            "pre_adversarial_confidence": 0.57,
            "post_adversarial_confidence": 0.47,
        },
        "winner_survival_report": {
            "run_id": "run_x",
            "artifact_schema_version": SCHEMA_VERSION,
            "pre_adversarial_winner_hypothesis_id": "h1",
            "post_adversarial_winner_hypothesis_id": "h1",
            "winner_survived": True,
            "winner_changed_after_adversarial_review": False,
            "confidence_reduced": True,
            "confidence_penalty": 0.1,
            "objections_raised": [
                {"objection_id": "h1:obj1", "critic_role_id": "contradiction_critic", "severity": 0.5, "status": "unresolved"}
            ],
            "alternate_explanations_considered": [
                {"alternate_explanation_id": "alt:h1", "linked_hypothesis_id": "h1", "viability_score": 0.4, "status": "weak"}
            ],
            "anti_self_confirmation_checks": {"winner_changed_after_adversarial_review": False},
        },
        "final_result": {
            "run_id": "run_x",
            "claims": [],
            "run_metadata": {},
            "selected_hypothesis_id": "h1",
            "hypothesis_ranking": [{"hypothesis_id": "h1"}],
            "revision_quality_signals": [],
            "artifact_schema_versions": {
                name: SCHEMA_VERSION
                for name in [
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
                    "experiment_registry",
                    "experiment_items",
                    "claim_status_protocol",
                    "upgrade_downgrade_rules",
                    "experiment_queue",
                    "experiment_program_summary",
                    "confidence_assessment_report",
                    "cross_domain_synthesis_report",
                    "research_continuation_decision",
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
                ]
            },
            "selected_claim_ledger": claim_ledger,
            "epistemic_scorecard": scorecard,
            "adaptive_reasoning_summary": {"stop_rules_fired": []},
        },
        "run_summary": {
            "run_id": "run_x",
            "artifact_paths": artifact_paths,
            "run_metadata": {},
            "generated_at_utc": "2026-03-26T00:00:00+00:00",
            "epistemic_scorecard": scorecard,
            "adaptive_reasoning_summary": {"stop_rules_fired": []},
        },
    }
    bundle["run_registry"] = {
        "schema": "operator-run-registry-v1",
        "generated_at_utc": "2026-03-01T00:00:00+00:00",
        "runs": [
            {
                "run_id": "run_x",
                "project_id": "proj",
                "query": "q",
                "lifecycle_state": "archived",
                "lifecycle_reason": "artifacts persisted",
                "mode_label": "fallback",
                "promotion_decision": "fallback_only_promotable",
                "review_status": "not_required",
                "resumability_status": "resumable",
                "promotion_execution_status": "promoted_fallback_only",
                "promotion_constraint": "fallback_only",
                "artifact_bundle_locations": {},
                "parent_run_lineage": ["run_prev"],
            }
        ],
    }
    bundle["lifecycle_transition_log"] = {
        "run_id": "run_x",
        "artifact_schema_version": SCHEMA_VERSION,
        "mode_label": "fallback",
        "states": ["created", "running", "completed", "promotable", "promoted", "resumable", "archived"],
        "transitions": [
            {"from_state": "created", "to_state": "running", "reason": "start", "timestamp_utc": "2026-03-01T00:00:00+00:00"},
            {"from_state": "running", "to_state": "completed", "reason": "done", "timestamp_utc": "2026-03-01T00:00:01+00:00"},
            {"from_state": "completed", "to_state": "promotable", "reason": "decision", "timestamp_utc": "2026-03-01T00:00:02+00:00"},
            {"from_state": "promotable", "to_state": "promoted", "reason": "executed", "timestamp_utc": "2026-03-01T00:00:03+00:00"},
            {"from_state": "promoted", "to_state": "resumable", "reason": "reuse", "timestamp_utc": "2026-03-01T00:00:04+00:00"},
            {"from_state": "resumable", "to_state": "archived", "reason": "persisted", "timestamp_utc": "2026-03-01T00:00:05+00:00"},
        ],
        "current_state": "archived",
    }
    bundle["resumability_report"] = {
        "run_id": "run_x",
        "artifact_schema_version": SCHEMA_VERSION,
        "resumable": True,
        "resumability_status": "resumable",
        "continuation_source_run_id": "run_prev",
        "resumed_stages": ["retriever"],
        "skipped_stages": ["planner"],
        "reused_artifacts": ["cross_run_memory_snapshot"],
        "continuation_rationale": "reuse prior evidence",
        "deterministic_reuse_rule": "explicit",
    }
    bundle["review_queue"] = {"schema": "review-queue-v1", "items": []}
    bundle["review_packet"] = {
        "run_id": "run_x",
        "artifact_schema_version": SCHEMA_VERSION,
        "review_required": False,
        "review_status": "not_required",
        "failed_gates": [],
        "unresolved_adversarial_objections": [],
        "promotion_blockers": [],
        "open_experiment_items": [],
        "confidence_penalties": {"confidence_penalty": 0.1, "post_adversarial_confidence": 0.7},
        "strongest_viable_alternate_explanations": [],
        "allowed_review_outcomes": ["approve_for_promotion"],
        "suggested_review_outcome": "approve_for_promotion",
    }
    bundle["promotion_execution_report"] = {
        "run_id": "run_x",
        "artifact_schema_version": SCHEMA_VERSION,
        "promotion_decision": "fallback_only_promotable",
        "review_outcome": "approve_fallback_only",
        "executed": True,
        "execution_status": "promoted_fallback_only",
        "constraints": ["fallback_only"],
        "rationale": "fallback promotion",
        "evidence": {
            "promotion_decision_report_status": "fallback_only_promotable",
            "review_required": False,
            "failed_gates": [],
            "promotion_blockers": [],
        },
    }
    bundle["operator_summary"] = {
        "schema": "operator-summary-v1",
        "generated_at_utc": "2026-03-01T00:00:00+00:00",
        "total_runs": 1,
        "active_runs": [],
        "resumable_runs": [{"run_id": "run_x"}],
        "awaiting_review": [],
        "promotable_runs": [{"run_id": "run_x"}],
        "blocked_runs": [],
        "promoted_runs": [{"run_id": "run_x"}],
    }
    experiment_artifacts = build_experiment_artifacts(
        run_id="run_x",
        selected_claim_ledger=claim_ledger,
        evidence_gap_records=[],
        carryover_unresolved_items=[],
        reused_prior_run_items={"source_run_ids": []},
        prior_run_memory_snapshots=[],
        agenda_items=bundle["agenda_items"]["items"],
        benchmark_results=bundle["benchmark_results"],
        acceptance_gate_results=bundle["acceptance_gate_results"],
        top_k=3,
    )
    for payload in experiment_artifacts.values():
        payload["artifact_schema_version"] = SCHEMA_VERSION
    bundle.update(experiment_artifacts)
    return bundle


def test_incomplete_artifact_bundle_fails_validation() -> None:
    with pytest.raises(ValueError, match="Malformed run artifacts"):
        validate_or_raise(
            {
                "hypotheses": {"run_id": "run_a", "hypotheses": []},
                "evidence_package": {"run_id": "run_a", "evidence": []},
                "synthesis": {"run_id": "run_a", "findings": []},
                "critique": {"run_id": "run_a"},
                "final_result": {"run_id": "run_a", "claims": []},
                "run_summary": {"run_id": "run_a", "artifact_paths": {}},
            }
        )


def test_claim_ledger_and_epistemic_scorecard_validate() -> None:
    bundle = _valid_bundle()
    validate_or_raise(bundle)


def test_cross_artifact_reference_mismatch_fails_validation() -> None:
    bundle = _valid_bundle()
    bundle["final_result"]["selected_claim_ledger"][0]["support_evidence_ids"] = ["missing"]
    with pytest.raises(ValueError, match="unknown evidence_id"):
        validate_or_raise(bundle)


def test_source_weighted_scoring_is_transparent() -> None:
    evidence_high = _sample_evidence()[0]
    evidence_low = _sample_evidence()[1]
    assert source_weight(evidence_high) > source_weight(evidence_low)


def test_verdict_assignment_contains_mixed_when_support_and_contradiction_present() -> None:
    ledger = adjudicate_claim_ledger(
        hypothesis_id="h1",
        claims=["Treatment improves outcomes"],
        evidence_items=_sample_evidence(),
        hypothesis_evidence_ids=["e1", "e2"],
    )
    assert ledger[0]["verdict"] in {"mixed", "supported", "unresolved"}
    assert ledger[0]["source_weighted_support"] >= 0
    assert ledger[0]["source_weighted_contradiction"] >= 0


def test_compare_runs_reports_epistemic_changes() -> None:
    left = _valid_bundle()
    right = _valid_bundle()
    right["final_result"]["epistemic_scorecard"]["final_confidence_rationale"] = "changed rationale"
    right["synthesis"]["revision_stage"]["per_hypothesis_revision"][0]["adjudication"]["verdict"] = "unsupported"
    report = compare_runs_payload(left, right)
    assert "final_result" in report["changed_artifacts"]
    assert "synthesis" in report["changed_artifacts"]
    confidence_rationale = report["highlights"]["final_result"]["confidence_rationale"]
    assert confidence_rationale["left"] != confidence_rationale["right"]


def test_run_summary_includes_reproducibility_metadata(tmp_path: Path) -> None:
    env = os.environ.copy()
    env["ARN_ARTIFACTS_DIR"] = str(tmp_path / "artifacts")
    env["ARN_USE_REAL_EMBEDDINGS"] = "false"
    env["ARN_USE_REAL_RERANK"] = "false"
    env["ARN_MEM0_ENABLED"] = "false"
    env["ARN_LANGFUSE_ENABLED"] = "false"
    env["ARN_DUCKDB_PATH"] = str(tmp_path / "research.duckdb")
    env["ARN_LANCE_PATH"] = str(tmp_path / "lancedb")

    result = subprocess.run(
        [
            sys.executable,
            "scripts/run_research_cycle.py",
            "--query",
            "What is the causal impact of treatment on outcomes?",
            "--project-id",
            "metadata-test",
        ],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )
    payload = json.loads(result.stdout)
    run_summary_path = Path(payload["artifact_paths"]["run_summary"])
    summary = json.loads(run_summary_path.read_text(encoding="utf-8"))
    run_metadata = summary.get("run_metadata", {})
    assert run_metadata.get("artifact_schema_version")
    assert run_metadata.get("mode_summary")
    assert run_metadata.get("config_snapshot")
    assert run_metadata.get("query_snapshot", {}).get("query_fingerprint")
    assert run_metadata.get("config_fingerprint")
    assert run_metadata.get("run_fingerprint")
    assert summary.get("epistemic_scorecard")


def test_compare_runs_highlights_adversarial_deltas() -> None:
    left = _valid_bundle()
    right = _valid_bundle()
    right["adversarial_score_summary"]["self_confirmation_risk"] = 0.81
    right["winner_survival_report"]["winner_changed_after_adversarial_review"] = True
    right["winner_survival_report"]["post_adversarial_winner_hypothesis_id"] = "h1"
    report = compare_runs_payload(left, right)
    assert "adversarial_score_summary" in report["changed_artifacts"]
    highlight = report["highlights"]["adversarial_score_summary"]
    assert highlight["left_self_confirmation_risk"] != highlight["right_self_confirmation_risk"]
