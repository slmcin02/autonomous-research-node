from __future__ import annotations

from services.orchestrator.experiment_registry import CLAIM_STATUS_LADDER, CONFIDENCE_LADDER, build_experiment_artifacts
from services.orchestrator.research_artifacts import (
    _artifact_highlight,
    validate_claim_status_protocol,
    validate_experiment_items,
    validate_experiment_program_summary,
    validate_experiment_queue,
    validate_experiment_registry,
    validate_upgrade_downgrade_rules,
)


def test_build_experiment_artifacts_generates_registry_protocol_and_queue() -> None:
    generated = build_experiment_artifacts(
        run_id="run_2k",
        selected_claim_ledger=[
            {
                "claim_id": "c1",
                "hypothesis_id": "h1",
                "claim_text": "Treatment improves outcomes",
                "verdict": "unresolved",
                "coverage_score": 0.2,
                "contradiction_severity": "major",
                "evidence_balance": -0.2,
            },
            {
                "claim_id": "c2",
                "hypothesis_id": "h1",
                "claim_text": "Mechanism runs through adherence",
                "verdict": "mixed",
                "coverage_score": 0.52,
                "contradiction_severity": "minor",
                "evidence_balance": 0.1,
            },
        ],
        evidence_gap_records=[],
        carryover_unresolved_items=[
            {
                "source_run_id": "run_prev",
                "prior_claim_id": "old-c1",
                "mapped_current_claim_id": "c1",
                "carryover_status": "remained_unresolved",
            }
        ],
        reused_prior_run_items={
            "source_run_ids": ["run_prev"],
            "seed_hypotheses": [
                {
                    "source_run_id": "run_prev",
                    "hypothesis_id": "h2",
                    "statement": "Null effect",
                    "reuse_type": "previously_rejected",
                }
            ],
        },
        prior_run_memory_snapshots=[
            {
                "run_id": "run_prev",
                "unresolved_claims": [{"claim_text": "Treatment improves outcomes"}],
            }
        ],
        agenda_items=[{"agenda_item_id": "a1", "claim_id": "c1", "item_type": "persistent_open_problem"}],
        benchmark_results={"pass_rate": 0.65},
        acceptance_gate_results={"failed_gate_ids": ["gate-1"]},
        top_k=3,
    )

    assert generated["experiment_registry"]["status_ladder"] == CLAIM_STATUS_LADDER
    assert generated["experiment_registry"]["item_count"] >= 2
    assert generated["experiment_queue"]["queue_size"] <= 3
    first = generated["experiment_items"]["items"][0]
    assert first["upgrade_downgrade_rules"]["status_ladder"] == CLAIM_STATUS_LADDER


def test_experiment_validators_accept_well_formed_payloads() -> None:
    generated = build_experiment_artifacts(
        run_id="run_ok",
        selected_claim_ledger=[
            {
                "claim_id": "c1",
                "hypothesis_id": "h1",
                "claim_text": "Claim",
                "verdict": "unresolved",
                "coverage_score": 0.3,
                "contradiction_severity": "none",
                "evidence_balance": 0.0,
            }
        ],
        evidence_gap_records=[],
        carryover_unresolved_items=[],
        reused_prior_run_items={},
        prior_run_memory_snapshots=[],
        agenda_items=[],
        benchmark_results={},
        acceptance_gate_results={},
        top_k=2,
    )

    assert validate_experiment_registry(generated["experiment_registry"]) == []
    assert validate_experiment_items(generated["experiment_items"]) == []
    assert validate_claim_status_protocol(generated["claim_status_protocol"]) == []
    assert validate_upgrade_downgrade_rules(generated["upgrade_downgrade_rules"]) == []
    assert validate_experiment_queue(generated["experiment_queue"]) == []
    assert validate_experiment_program_summary(generated["experiment_program_summary"]) == []


def test_compare_highlights_include_experiment_bundle_changes() -> None:
    left = {"items": [{"experiment_id": "exp-1", "priority_score": 0.6, "target_claim_status": "supported"}]}
    right = {"items": [{"experiment_id": "exp-1", "priority_score": 0.8, "target_claim_status": "weakened"}]}

    highlight = _artifact_highlight("experiment_items", left, right)
    assert highlight["priority_changes"][0]["experiment_id"] == "exp-1"
    assert highlight["status_path_changes"][0]["right_target"] == "weakened"


def test_confidence_ladder_and_correlation_only_no_overpromotion() -> None:
    generated = build_experiment_artifacts(
        run_id="run_conf",
        selected_claim_ledger=[
            {
                "claim_id": "c_corr",
                "hypothesis_id": "h1",
                "claim_text": "Correlated but unproven relationship",
                "verdict": "supported",
                "coverage_score": 0.82,
                "contradiction_severity": "minor",
                "evidence_balance": 0.4,
                "support_evidence_ids": ["e1", "e2", "e3"],
                "contradicting_evidence_ids": [],
                "correlation_only": True,
            }
        ],
        evidence_gap_records=[],
        carryover_unresolved_items=[],
        reused_prior_run_items={},
        prior_run_memory_snapshots=[],
        agenda_items=[],
        benchmark_results={},
        acceptance_gate_results={},
        top_k=1,
    )
    confidence = generated["confidence_assessment_report"]
    assert confidence["confidence_ladder"] == CONFIDENCE_LADDER
    claim = confidence["claims"][0]
    assert claim["correlation_only"] is True
    assert claim["confidence_tier"] != "strongly_supported"

    continuation = generated["research_continuation_decision"]["claims"][0]
    assert continuation["continue_research"] is True
    assert continuation["require_stronger_verification"] is True


def test_strongly_supported_vs_speculative_stay_separate() -> None:
    generated = build_experiment_artifacts(
        run_id="run_sep",
        selected_claim_ledger=[
            {
                "claim_id": "c_strong",
                "hypothesis_id": "h1",
                "claim_text": "Convergent support claim",
                "verdict": "supported",
                "coverage_score": 0.8,
                "contradiction_severity": "none",
                "evidence_balance": 0.5,
                "support_evidence_ids": ["e1", "e2"],
                "contradicting_evidence_ids": [],
                "causal_signal_present": True,
                "benchmark_signal_present": True,
            },
            {
                "claim_id": "c_spec",
                "hypothesis_id": "h1",
                "claim_text": "Mixed signal claim",
                "verdict": "mixed",
                "coverage_score": 0.5,
                "contradiction_severity": "moderate",
                "evidence_balance": 0.01,
                "support_evidence_ids": ["e3"],
                "contradicting_evidence_ids": ["e4"],
            },
        ],
        evidence_gap_records=[],
        carryover_unresolved_items=[],
        reused_prior_run_items={},
        prior_run_memory_snapshots=[],
        agenda_items=[],
        benchmark_results={},
        acceptance_gate_results={},
        top_k=2,
    )
    by_id = {row["claim_id"]: row for row in generated["confidence_assessment_report"]["claims"]}
    assert by_id["c_strong"]["confidence_tier"] == "strongly_supported"
    assert by_id["c_spec"]["confidence_tier"] == "speculative"
