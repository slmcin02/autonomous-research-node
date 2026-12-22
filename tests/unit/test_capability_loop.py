from __future__ import annotations

import pytest

from services.orchestrator.capability_loop import (
    CapabilityCandidate,
    ChallengerAnalysis,
    ExperimentProposal,
    LearningEfficiencyMetrics,
    OutcomeUpdate,
    RejectionMemoryRegistry,
    build_rabbit_evidence_packet,
)


def _sample_objects() -> tuple[
    CapabilityCandidate,
    ChallengerAnalysis,
    ExperimentProposal,
    LearningEfficiencyMetrics,
]:
    candidate = CapabilityCandidate(
        candidate_id="CAP-2026-001",
        title="Hybrid BM25 + dense embedding shadow retrieval",
        source_class="weak_evidence_or_retrieval",
        domain="rabbit_local",
        hypothesis="Adding dense local embeddings improves recall on multi-doc queries without hurting VRAM",
        expected_gain="+20% top-5 recall with keep_alive=0 VRAM hygiene",
        baseline_ref="deterministic_token_hash_v1",
        reusable_cross_domain=True,
        transfer_assumptions=("Receiving domain must enforce corpus trust and PII boundaries",),
    )
    challenger = ChallengerAnalysis(
        candidate_id="CAP-2026-001",
        alternatives_considered=("BM25 query expansion only", "Larger 4B embedder"),
        counter_evidence=("Dense embeddings add index build latency and disk footprint",),
        failure_modes=("VRAM stranding if keep_alive is nonzero", "Indexing untrusted exports"),
        supporting_evidence=("0.6B embedder fits cleanly within 6 GiB free VRAM budget",),
    )
    proposal = ExperimentProposal(
        proposal_id="EXP-2026-001",
        candidate_id="CAP-2026-001",
        baseline_config="shadow_lexical_only",
        candidate_config="shadow_hybrid_qwen3_0.6b_keepalive_0",
        success_criteria=("0 embed failures", "resident_model_count == 0 after build"),
        failure_criteria=("live LanceDB mutated", "GPU temp > 80C"),
        rollback_path="Delete shadow_index_v1.sqlite3; live 6-doc LanceDB untouched",
        max_wall_seconds=120,
        max_ram_mib=2048,
    )
    metrics = LearningEfficiencyMetrics(
        time_to_evidence_sec=32.3,
        duplicate_work_rate=0.05,
        source_diversity_score=0.85,
        contradiction_discovery_rate=0.20,
        experiment_yield=0.90,
        resource_cost_delta_pct=4.5,
        human_intervention_count=0,
        regression_count=0,
        reusable_skill_gain=0.75,
    )
    return candidate, challenger, proposal, metrics


def test_capability_loop_builds_deterministic_rabbit_evidence_packet() -> None:
    candidate, challenger, proposal, metrics = _sample_objects()
    outcome = OutcomeUpdate(
        proposal_id="EXP-2026-001",
        candidate_id="CAP-2026-001",
        verdict="CANDIDATE_WIN",
        reason="299 docs / 1,748 chunks embedded with 0 failures and empty post-run VRAM",
        metrics=metrics,
        run_receipt_ref="receipt:shadow_build_20261221",
    )

    first = build_rabbit_evidence_packet(
        candidate=candidate,
        challenger=challenger,
        proposal=proposal,
        outcome=outcome,
    )
    second = build_rabbit_evidence_packet(
        candidate=candidate,
        challenger=challenger,
        proposal=proposal,
        outcome=outcome,
    )

    assert first["schema"] == "rabbit_research_capability_loop_v1"
    assert first["authority_boundary"]["auto_promotion_allowed"] is False
    assert first["packet_sha256"] == second["packet_sha256"]
    assert len(first["packet_sha256"]) == 64


def test_rejection_memory_blocks_retest_until_material_condition_changes() -> None:
    _, _, _, metrics = _sample_objects()
    registry = RejectionMemoryRegistry()
    registry.record_outcome(
        OutcomeUpdate(
            proposal_id="EXP-2026-002",
            candidate_id="CAP-2026-002",
            verdict="REJECTED",
            reason="30B model exceeded 8 GiB VRAM budget on GTX 1080",
            metrics=metrics,
            run_receipt_ref="receipt:vram_oom_20261221",
        )
    )

    allowed_without_change, msg = registry.can_retest("CAP-2026-002")
    assert allowed_without_change is False
    assert "retest_blocked" in msg

    allowed_with_hardware_change, msg2 = registry.can_retest(
        "CAP-2026-002",
        material_change_class="hardware",
        change_evidence="Upgraded workstation GPU to 24 GiB VRAM",
    )
    assert allowed_with_hardware_change is True
    assert "retest_allowed_material_hardware_change" in msg2


def test_contracts_fail_closed_on_missing_challenger_or_silent_promotion() -> None:
    with pytest.raises(ValueError, match="counter_evidence"):
        ChallengerAnalysis(
            candidate_id="CAP-1",
            alternatives_considered=("Alt A",),
            counter_evidence=(),
            failure_modes=("Fail A",),
        )

    with pytest.raises(ValueError, match="silent production mutation"):
        ExperimentProposal(
            proposal_id="EXP-1",
            candidate_id="CAP-1",
            baseline_config="a",
            candidate_config="b",
            success_criteria=("ok",),
            failure_criteria=("fail",),
            rollback_path="revert",
            max_wall_seconds=60,
            max_ram_mib=512,
            silent_production_mutation=True,
        )

    with pytest.raises(ValueError, match="transfer_assumptions"):
        CapabilityCandidate(
            candidate_id="CAP-X",
            title="Cross-domain transfer without constraints",
            source_class="new_tool_or_model",
            domain="nova",
            hypothesis="Transfer works everywhere",
            expected_gain="speed",
            baseline_ref="v1",
            reusable_cross_domain=True,
            transfer_assumptions=(),
        )
