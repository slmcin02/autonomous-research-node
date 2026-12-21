import json
import time
from pathlib import Path

from services.config import get_settings
from services.eval.benchmark_governance import (
    build_promotion_decision_report,
    build_trust_signal_summary,
    evaluate_acceptance_gates,
    evaluate_benchmark_corpus,
    load_benchmark_corpus,
)
from services.orchestrator.adjudication import build_epistemic_scorecard
from services.orchestrator.artifacts import write_run_artifact
from services.orchestrator.cross_run_memory import (
    build_cross_run_delta_summary,
    build_cross_run_memory_snapshot,
    map_carryover_unresolved_items,
)
from services.orchestrator.experiment_registry import build_experiment_artifacts
from services.orchestrator.hardening import (
    build_artifact_bundle_manifest,
    build_canonical_field_map,
    build_compatibility_check_report,
    build_operator_workflow_summary,
    build_performance_budget_report,
    build_recovery_report,
    build_release_candidate_report,
    build_release_readiness_report,
    build_replay_report,
    build_schema_version_registry,
    evaluate_manifest_integrity,
)
from services.orchestrator.mode_parity import (
    build_mode_capability_manifest,
    build_real_mode_readiness_report,
    build_structural_parity_report,
    evaluate_adapter_contracts,
    mode_quality_delta,
)
from services.orchestrator.operator_control import (
    build_operator_summary,
    build_promotion_execution_report,
    build_resumability_report,
    build_review_packet,
    lifecycle_from_reports,
    update_run_registry,
)
from services.orchestrator.research_agenda import build_research_program_artifacts
from services.orchestrator.research_artifacts import (
    artifact_versions,
    load_run_artifacts,
    validate_or_raise,
    write_mode_quality_delta_report,
)
from services.orchestrator.state import ClaimRecord, RunState
from services.storage.provenance import now_iso, stable_id


def run(state: RunState, artifacts_dir: str, tracer=None) -> RunState:
    archive_id = stable_id("arc", state.run_id + now_iso())
    out_dir = Path(artifacts_dir) / "claims"
    out_dir.mkdir(parents=True, exist_ok=True)
    claims = [
        ClaimRecord(
            claim_id=c.claim_id,
            statement=c.text,
            status=c.status,
            confidence=c.confidence,
            uncertainty_notes=c.uncertainty_notes,
            formalizable=c.formalizable,
            causal_status=c.causal_status,
            evidence_for=c.evidence_ids,
            evidence_against=c.opposing_evidence_ids,
        ).model_dump()
        for c in state.candidate_claims
    ]

    selected_hypothesis = next((h for h in state.hypotheses if h.get("hypothesis_id") == state.selected_hypothesis_id), None)
    selected_claim_ledger = list(selected_hypothesis.get("claim_ledger", [])) if selected_hypothesis else []
    epistemic_scorecard = build_epistemic_scorecard(
        selected_hypothesis_id=state.selected_hypothesis_id,
        selected_claim_ledger=selected_claim_ledger,
    )

    state.archive_id = archive_id
    expected_artifact_paths = {
        "hypotheses": f"{artifacts_dir}/runs/{state.run_id}/hypotheses.json",
        "evidence_package": f"{artifacts_dir}/runs/{state.run_id}/evidence_package.json",
        "synthesis": f"{artifacts_dir}/runs/{state.run_id}/synthesis.json",
        "critique": f"{artifacts_dir}/runs/{state.run_id}/critique.json",
        "evidence_gap_records": f"{artifacts_dir}/runs/{state.run_id}/evidence_gap_records.json",
        "followup_retrieval_results": f"{artifacts_dir}/runs/{state.run_id}/followup_retrieval_results.json",
        "challenger_retrieval_results": f"{artifacts_dir}/runs/{state.run_id}/challenger_retrieval_results.json",
        "readjudication_deltas": f"{artifacts_dir}/runs/{state.run_id}/readjudication_deltas.json",
        "cross_run_memory_snapshot": f"{artifacts_dir}/runs/{state.run_id}/cross_run_memory_snapshot.json",
        "reused_prior_run_items": f"{artifacts_dir}/runs/{state.run_id}/reused_prior_run_items.json",
        "carryover_unresolved_items": f"{artifacts_dir}/runs/{state.run_id}/carryover_unresolved_items.json",
        "cross_run_delta_summary": f"{artifacts_dir}/runs/{state.run_id}/cross_run_delta_summary.json",
        "research_agenda": f"{artifacts_dir}/runs/{state.run_id}/research_agenda.json",
        "agenda_items": f"{artifacts_dir}/runs/{state.run_id}/agenda_items.json",
        "agenda_priority_scores": f"{artifacts_dir}/runs/{state.run_id}/agenda_priority_scores.json",
        "program_summary": f"{artifacts_dir}/runs/{state.run_id}/program_summary.json",
        "persistent_carryover_items": f"{artifacts_dir}/runs/{state.run_id}/persistent_carryover_items.json",
        "top_priority_action_queue": f"{artifacts_dir}/runs/{state.run_id}/top_priority_action_queue.json",
        "experiment_registry": f"{artifacts_dir}/runs/{state.run_id}/experiment_registry.json",
        "experiment_items": f"{artifacts_dir}/runs/{state.run_id}/experiment_items.json",
        "claim_status_protocol": f"{artifacts_dir}/runs/{state.run_id}/claim_status_protocol.json",
        "upgrade_downgrade_rules": f"{artifacts_dir}/runs/{state.run_id}/upgrade_downgrade_rules.json",
        "experiment_queue": f"{artifacts_dir}/runs/{state.run_id}/experiment_queue.json",
        "experiment_program_summary": f"{artifacts_dir}/runs/{state.run_id}/experiment_program_summary.json",
        "confidence_assessment_report": f"{artifacts_dir}/runs/{state.run_id}/confidence_assessment_report.json",
        "cross_domain_synthesis_report": f"{artifacts_dir}/runs/{state.run_id}/cross_domain_synthesis_report.json",
        "research_continuation_decision": f"{artifacts_dir}/runs/{state.run_id}/research_continuation_decision.json",
        "mode_capability_manifest": f"{artifacts_dir}/runs/{state.run_id}/mode_capability_manifest.json",
        "adapter_contract_results": f"{artifacts_dir}/runs/{state.run_id}/adapter_contract_results.json",
        "structural_parity_report": f"{artifacts_dir}/runs/{state.run_id}/structural_parity_report.json",
        "mode_quality_delta_report": f"{artifacts_dir}/runs/{state.run_id}/mode_quality_delta_report.json",
        "real_mode_readiness_report": f"{artifacts_dir}/runs/{state.run_id}/real_mode_readiness_report.json",
        "benchmark_corpus_manifest": f"{artifacts_dir}/runs/{state.run_id}/benchmark_corpus_manifest.json",
        "benchmark_results": f"{artifacts_dir}/runs/{state.run_id}/benchmark_results.json",
        "acceptance_gate_results": f"{artifacts_dir}/runs/{state.run_id}/acceptance_gate_results.json",
        "promotion_decision_report": f"{artifacts_dir}/runs/{state.run_id}/promotion_decision_report.json",
        "trust_signal_summary": f"{artifacts_dir}/runs/{state.run_id}/trust_signal_summary.json",
        "adversarial_critic_report": f"{artifacts_dir}/runs/{state.run_id}/adversarial_critic_report.json",
        "alternate_explanations": f"{artifacts_dir}/runs/{state.run_id}/alternate_explanations.json",
        "anti_self_confirmation_report": f"{artifacts_dir}/runs/{state.run_id}/anti_self_confirmation_report.json",
        "adversarial_score_summary": f"{artifacts_dir}/runs/{state.run_id}/adversarial_score_summary.json",
        "winner_survival_report": f"{artifacts_dir}/runs/{state.run_id}/winner_survival_report.json",
        "run_registry": f"{artifacts_dir}/run_registry.json",
        "lifecycle_transition_log": f"{artifacts_dir}/runs/{state.run_id}/lifecycle_transition_log.json",
        "resumability_report": f"{artifacts_dir}/runs/{state.run_id}/resumability_report.json",
        "review_queue": f"{artifacts_dir}/review_queue.json",
        "review_packet": f"{artifacts_dir}/runs/{state.run_id}/review_packet.json",
        "promotion_execution_report": f"{artifacts_dir}/runs/{state.run_id}/promotion_execution_report.json",
        "operator_summary": f"{artifacts_dir}/operator_summary.json",
        "final_result": f"{artifacts_dir}/runs/{state.run_id}/final_result.json",
        "run_summary": f"{artifacts_dir}/runs/{state.run_id}/run_summary.json",
        "replay_report": f"{artifacts_dir}/runs/{state.run_id}/replay_report.json",
        "recovery_report": f"{artifacts_dir}/runs/{state.run_id}/recovery_report.json",
        "artifact_bundle_manifest": f"{artifacts_dir}/runs/{state.run_id}/artifact_bundle_manifest.json",
        "schema_version_registry": f"{artifacts_dir}/runs/{state.run_id}/schema_version_registry.json",
        "performance_budget_report": f"{artifacts_dir}/runs/{state.run_id}/performance_budget_report.json",
        "release_readiness_report": f"{artifacts_dir}/runs/{state.run_id}/release_readiness_report.json",
        "canonical_field_map": f"{artifacts_dir}/runs/{state.run_id}/canonical_field_map.json",
        "compatibility_check_report": f"{artifacts_dir}/runs/{state.run_id}/compatibility_check_report.json",
        "operator_workflow_summary": f"{artifacts_dir}/runs/{state.run_id}/operator_workflow_summary.json",
        "release_candidate_report": f"{artifacts_dir}/runs/{state.run_id}/release_candidate_report.json",
    }
    hypotheses_artifact = {
        "run_id": state.run_id,
        "query": state.user_query,
        "artifact_schema_version": state.run_metadata.get("artifact_schema_version"),
        "hypotheses": state.hypotheses,
        "ranking": state.hypothesis_ranking,
        "selected_hypothesis_id": state.selected_hypothesis_id,
        "run_metadata": state.run_metadata,
    }
    carryover_items = map_carryover_unresolved_items(
        prior_items=state.reused_prior_run_items or {},
        selected_claim_ledger=selected_claim_ledger,
        current_evidence_gaps=state.evidence_gap_records,
    )
    state.carryover_unresolved_items = carryover_items

    cross_run_delta_summary = build_cross_run_delta_summary(
        run_id=state.run_id,
        reused_items=state.reused_prior_run_items or {},
        carryover_items=carryover_items,
        prior_snapshots=state.prior_run_memory_snapshots or [],
        selected_hypothesis_id=state.selected_hypothesis_id,
        selected_claim_ledger=selected_claim_ledger,
        current_stop_reasons=list(state.adaptive_reasoning_summary.get("stop_rules_fired", [])),
        current_ranking=state.hypothesis_ranking,
    )
    state.cross_run_delta_summary = cross_run_delta_summary
    agenda_artifacts = build_research_program_artifacts(
        run_id=state.run_id,
        selected_hypothesis_id=state.selected_hypothesis_id,
        selected_claim_ledger=selected_claim_ledger,
        evidence_gap_records=state.evidence_gap_records,
        carryover_unresolved_items=carryover_items,
        reused_prior_run_items=state.reused_prior_run_items or {},
        prior_run_memory_snapshots=state.prior_run_memory_snapshots or [],
        adaptive_reasoning_summary=state.adaptive_reasoning_summary,
        hypothesis_ranking=state.hypothesis_ranking,
        top_k=5,
    )
    for payload in agenda_artifacts.values():
        payload["artifact_schema_version"] = state.run_metadata.get("artifact_schema_version")
    state.research_agenda = agenda_artifacts["research_agenda"]
    state.agenda_items = list(agenda_artifacts["agenda_items"].get("items", []))
    state.agenda_priority_scores = list(agenda_artifacts["agenda_priority_scores"].get("scores", []))
    state.program_summary = agenda_artifacts["program_summary"]
    state.persistent_carryover_items = list(agenda_artifacts["persistent_carryover_items"].get("items", []))
    state.top_priority_action_queue = list(agenda_artifacts["top_priority_action_queue"].get("queue", []))

    runtime_plane_details = {
        "retrieval": state.run_metadata.get("mode_summary", {}).get("retrieval", {}),
        "graph": state.run_metadata.get("mode_summary", {}).get("graph", {}),
        "memory": state.run_metadata.get("mode_summary", {}).get("memory", {}),
        "causal": {
            "mode": (
                "real"
                if "mode': 'real'" in str(state.causal_notes or "") or '"mode": "real"' in str(state.causal_notes or "")
                else "fallback"
            ),
            "backend": "dowhy+econml_or_fallback",
            "status": "derived_from_causal_refuter_output",
        },
        "observability": state.run_metadata.get("mode_summary", {}).get("observability", {}),
    }
    mode_capability_manifest = build_mode_capability_manifest(
        run_id=state.run_id,
        artifact_schema_version=state.run_metadata.get("artifact_schema_version"),
        plane_details=runtime_plane_details,
        adaptive_reasoning_summary=state.adaptive_reasoning_summary,
        research_agenda=state.research_agenda,
    )
    settings = get_settings()
    adapter_contract_results = evaluate_adapter_contracts(
        run_id=state.run_id,
        artifact_schema_version=state.run_metadata.get("artifact_schema_version"),
        retrieval_store=None,
        graph_client=None,
        mem0_client=None,
        tracer=tracer,
        probe_query=state.user_query,
        evidence_rows=list(state.evidence_package.get("evidence", [])),
        memory_payload={"notes": [], "memory_mode": runtime_plane_details.get("memory", {}).get("mode", "unknown")},
    )
    final_result = {
        "run_id": state.run_id,
        "archive_id": archive_id,
        "query": state.user_query,
        "generated_at_utc": now_iso(),
        "artifact_schema_versions": artifact_versions(),
        "run_metadata": state.run_metadata,
        "claims": claims,
        "causal_notes": state.causal_notes,
        "formal_notes": state.formal_notes,
        "execution_notes": state.execution_notes,
        "selected_hypothesis_id": state.selected_hypothesis_id,
        "selected_claim_ledger": selected_claim_ledger,
        "epistemic_scorecard": epistemic_scorecard,
        "hypothesis_ranking": state.hypothesis_ranking,
        "rejected_hypotheses": [r for r in state.hypothesis_ranking if not r.get("selected")],
        "revision_quality_signals": [h.get("revision_quality_signals", {}) for h in state.hypotheses],
        "evidence_gap_records": state.evidence_gap_records,
        "followup_retrieval_results": state.followup_retrieval_results,
        "challenger_retrieval_results": state.challenger_retrieval_results,
        "readjudication_deltas": state.readjudication_deltas,
        "adaptive_reasoning_summary": state.adaptive_reasoning_summary,
        "prior_run_memory_snapshots": state.prior_run_memory_snapshots,
        "reused_prior_run_items": state.reused_prior_run_items,
        "carryover_unresolved_items": carryover_items,
        "cross_run_delta_summary": cross_run_delta_summary,
        "research_agenda": state.research_agenda,
        "agenda_items": state.agenda_items,
        "agenda_priority_scores": state.agenda_priority_scores,
        "program_summary": state.program_summary,
        "persistent_carryover_items": state.persistent_carryover_items,
        "top_priority_action_queue": state.top_priority_action_queue,
        "experiment_registry": state.experiment_registry,
        "experiment_items": state.experiment_items,
        "claim_status_protocol": state.claim_status_protocol,
        "upgrade_downgrade_rules": state.upgrade_downgrade_rules,
        "experiment_queue": state.experiment_queue,
        "experiment_program_summary": state.experiment_program_summary,
        "confidence_assessment_report": getattr(state, "confidence_assessment_report", {}),
        "cross_domain_synthesis_report": getattr(state, "cross_domain_synthesis_report", {}),
        "research_continuation_decision": getattr(state, "research_continuation_decision", {}),
        "adversarial_critic_report": state.adversarial_critic_report,
        "alternate_explanations": state.alternate_explanations,
        "anti_self_confirmation_report": state.anti_self_confirmation_report,
        "adversarial_score_summary": state.adversarial_score_summary,
        "winner_survival_report": state.winner_survival_report,
        "mode_capability_manifest": mode_capability_manifest,
        "adapter_contract_results": adapter_contract_results,
        "node_progress": [*state.node_progress, "archivist"],
    }
    real_mode_readiness_report = build_real_mode_readiness_report(
        run_id=state.run_id,
        artifact_schema_version=state.run_metadata.get("artifact_schema_version"),
        settings=settings,
        plane_details=runtime_plane_details,
    )
    pre_parity_artifacts = {
        "final_result": final_result,
        "run_summary": {
            "run_id": state.run_id,
            "artifact_paths": expected_artifact_paths,
            "node_progress": [*state.node_progress, "archivist"],
            "generated_at_utc": now_iso(),
        },
        "mode_capability_manifest": mode_capability_manifest,
        "adapter_contract_results": adapter_contract_results,
        "real_mode_readiness_report": real_mode_readiness_report,
    }
    structural_parity_report = build_structural_parity_report(
        run_id=state.run_id,
        artifact_schema_version=state.run_metadata.get("artifact_schema_version"),
        artifacts=pre_parity_artifacts,
    )
    previous_quality_deltas = []
    try:
        for source_run_id in (state.reused_prior_run_items or {}).get("source_run_ids", []):
            prior = load_run_artifacts(artifacts_dir, source_run_id)
            if prior and prior.get("mode_capability_manifest"):
                previous_quality_deltas.append(
                    {
                        "source_run_id": source_run_id,
                        "delta": mode_quality_delta(prior, {
                            **pre_parity_artifacts,
                            "evidence_package": state.evidence_package,
                            "agenda_items": agenda_artifacts["agenda_items"],
                            "carryover_unresolved_items": {
                                "run_id": state.run_id,
                                "items": carryover_items,
                            },
                        }),
                    }
                )
    except Exception:
        previous_quality_deltas = []
    mode_quality_delta_report = write_mode_quality_delta_report(
        run_id=state.run_id,
        artifact_schema_version=state.run_metadata.get("artifact_schema_version"),
        mode_label=mode_capability_manifest.get("mode_label", "unknown"),
        deltas=previous_quality_deltas,
    )
    benchmark_corpus_path = Path(__file__).resolve().parents[3] / "benchmarks" / "corpus" / "phase2j_elite_benchmark_corpus.json"
    benchmark_corpus_manifest = load_benchmark_corpus(benchmark_corpus_path)
    benchmark_artifact_view = {
        "final_result": final_result,
        "research_agenda": state.research_agenda,
        "agenda_items": agenda_artifacts["agenda_items"],
        "agenda_priority_scores": agenda_artifacts["agenda_priority_scores"],
        "structural_parity_report": structural_parity_report,
        "mode_capability_manifest": mode_capability_manifest,
        "real_mode_readiness_report": real_mode_readiness_report,
    }
    benchmark_results = evaluate_benchmark_corpus(corpus_manifest=benchmark_corpus_manifest, artifacts=benchmark_artifact_view)
    benchmark_results["artifact_schema_version"] = state.run_metadata.get("artifact_schema_version")
    benchmark_results["run_id"] = state.run_id
    acceptance_gate_results = evaluate_acceptance_gates(
        artifacts=benchmark_artifact_view,
        benchmark_results=benchmark_results,
        artifact_validation_errors=[],
    )
    acceptance_gate_results["artifact_schema_version"] = state.run_metadata.get("artifact_schema_version")
    experiment_artifacts = build_experiment_artifacts(
        run_id=state.run_id,
        selected_claim_ledger=selected_claim_ledger,
        evidence_gap_records=state.evidence_gap_records,
        carryover_unresolved_items=carryover_items,
        reused_prior_run_items=state.reused_prior_run_items or {},
        prior_run_memory_snapshots=state.prior_run_memory_snapshots or [],
        agenda_items=state.agenda_items,
        benchmark_results=benchmark_results,
        acceptance_gate_results=acceptance_gate_results,
        top_k=5,
    )
    for payload in experiment_artifacts.values():
        payload["artifact_schema_version"] = state.run_metadata.get("artifact_schema_version")
    state.experiment_registry = experiment_artifacts["experiment_registry"]
    state.experiment_items = list(experiment_artifacts["experiment_items"].get("items", []))
    state.claim_status_protocol = list(experiment_artifacts["claim_status_protocol"].get("claims", []))
    state.upgrade_downgrade_rules = list(experiment_artifacts["upgrade_downgrade_rules"].get("rules", []))
    state.experiment_queue = list(experiment_artifacts["experiment_queue"].get("queue", []))
    state.experiment_program_summary = experiment_artifacts["experiment_program_summary"]
    state.confidence_assessment_report = experiment_artifacts["confidence_assessment_report"]
    state.cross_domain_synthesis_report = experiment_artifacts["cross_domain_synthesis_report"]
    state.research_continuation_decision = experiment_artifacts["research_continuation_decision"]
    final_result["experiment_registry"] = state.experiment_registry
    final_result["experiment_items"] = state.experiment_items
    final_result["claim_status_protocol"] = state.claim_status_protocol
    final_result["upgrade_downgrade_rules"] = state.upgrade_downgrade_rules
    final_result["experiment_queue"] = state.experiment_queue
    final_result["experiment_program_summary"] = state.experiment_program_summary
    final_result["confidence_assessment_report"] = state.confidence_assessment_report
    final_result["cross_domain_synthesis_report"] = state.cross_domain_synthesis_report
    final_result["research_continuation_decision"] = state.research_continuation_decision
    trust_signal_summary = build_trust_signal_summary(
        artifacts=benchmark_artifact_view,
        benchmark_results=benchmark_results,
        gate_results=acceptance_gate_results,
    )
    trust_signal_summary["artifact_schema_version"] = state.run_metadata.get("artifact_schema_version")
    promotion_decision_report = build_promotion_decision_report(
        artifacts=benchmark_artifact_view,
        benchmark_results=benchmark_results,
        gate_results=acceptance_gate_results,
        trust_signals=trust_signal_summary,
    )
    promotion_decision_report["artifact_schema_version"] = state.run_metadata.get("artifact_schema_version")

    resumability_report = build_resumability_report(
        run_id=state.run_id,
        artifact_schema_version=state.run_metadata.get("artifact_schema_version"),
        continuation_source_run_id=state.continuation_source_run_id,
        resumed_stages=list(state.resumed_stages),
        skipped_stages=list(state.skipped_stages),
        reused_artifacts=list(state.reused_artifacts),
        continuation_rationale=state.continuation_rationale,
    )
    review_packet = build_review_packet(
        run_id=state.run_id,
        artifact_schema_version=state.run_metadata.get("artifact_schema_version"),
        promotion_decision_report=promotion_decision_report,
        acceptance_gate_results=acceptance_gate_results,
        adversarial_critic_report=state.adversarial_critic_report,
        alternate_explanations=state.alternate_explanations,
        adversarial_score_summary=state.adversarial_score_summary,
        experiment_queue=state.experiment_queue,
    )
    promotion_execution_report = build_promotion_execution_report(
        run_id=state.run_id,
        artifact_schema_version=state.run_metadata.get("artifact_schema_version"),
        promotion_decision_report=promotion_decision_report,
        review_packet=review_packet,
        review_outcome=state.review_outcome,
    )
    lifecycle_transition_log, final_lifecycle_state = lifecycle_from_reports(
        run_id=state.run_id,
        artifact_schema_version=state.run_metadata.get("artifact_schema_version"),
        promotion_execution_report=promotion_execution_report,
        review_packet=review_packet,
        resumability_report=resumability_report,
        mode_label=mode_capability_manifest.get("mode_label", "unknown"),
    )
    state.lifecycle_state = final_lifecycle_state
    state.promotion_execution_status = promotion_execution_report.get("execution_status")

    summary = {
        "run_id": state.run_id,
        "archive_id": archive_id,
        "generated_at_utc": now_iso(),
        "artifact_schema_versions": artifact_versions(),
        "run_metadata": state.run_metadata,
        "artifact_paths": expected_artifact_paths,
        "node_progress": [*state.node_progress, "archivist"],
        "claim_count": len(claims),
        "evidence_count": len(state.evidence_package.get("evidence", [])),
        "hypothesis_count": len(state.hypotheses),
        "selected_hypothesis_id": state.selected_hypothesis_id,
        "epistemic_scorecard": epistemic_scorecard,
        "adaptive_reasoning_summary": state.adaptive_reasoning_summary,
        "cross_run_delta_summary": cross_run_delta_summary,
        "research_agenda": state.research_agenda,
        "program_summary": state.program_summary,
        "top_priority_action_queue": state.top_priority_action_queue,
        "experiment_registry": state.experiment_registry,
        "experiment_queue": state.experiment_queue,
        "experiment_program_summary": state.experiment_program_summary,
        "adversarial_critic_report": state.adversarial_critic_report,
        "alternate_explanations": state.alternate_explanations,
        "anti_self_confirmation_report": state.anti_self_confirmation_report,
        "adversarial_score_summary": state.adversarial_score_summary,
        "winner_survival_report": state.winner_survival_report,
        "mode_capability_manifest": mode_capability_manifest,
        "adapter_contract_results": adapter_contract_results,
        "structural_parity_report": structural_parity_report,
        "mode_quality_delta_report": mode_quality_delta_report,
        "real_mode_readiness_report": real_mode_readiness_report,
        "benchmark_results": benchmark_results,
        "acceptance_gate_results": acceptance_gate_results,
        "promotion_decision_report": promotion_decision_report,
        "trust_signal_summary": trust_signal_summary,
        "lifecycle_transition_log": lifecycle_transition_log,
        "resumability_report": resumability_report,
        "review_packet": review_packet,
        "promotion_execution_report": promotion_execution_report,
    }
    # The pre-write validator must see the *prospective* parent lineage.
    # An empty placeholder registry makes valid continuations impossible,
    # while simply disabling its integrity check would hide missing parents.
    parent_run_lineage = (
        [state.continuation_source_run_id]
        if state.continuation_source_run_id
        else list((state.reused_prior_run_items or {}).get("source_run_ids", []))
    )
    registry_preview_row = {
        "run_id": state.run_id,
        "project_id": state.project_id,
        "query": state.user_query,
        "lifecycle_state": final_lifecycle_state,
        "mode_label": mode_capability_manifest.get("mode_label", "unknown"),
        "promotion_decision": promotion_decision_report.get("decision"),
        "review_status": review_packet.get("review_status"),
        "resumability_status": resumability_report.get("resumability_status"),
        "artifact_bundle_locations": dict(expected_artifact_paths),
        "parent_run_lineage": list(parent_run_lineage),
    }
    validate_or_raise(
        {
            "hypotheses": hypotheses_artifact,
            "evidence_package": state.evidence_package,
            "synthesis": state.synthesis_output,
            "critique": state.critique_output,
            "evidence_gap_records": {
                "run_id": state.run_id,
                "artifact_schema_version": state.run_metadata.get("artifact_schema_version"),
                "records": state.evidence_gap_records,
            },
            "followup_retrieval_results": {
                "run_id": state.run_id,
                "artifact_schema_version": state.run_metadata.get("artifact_schema_version"),
                "results": state.followup_retrieval_results,
            },
            "challenger_retrieval_results": {
                "run_id": state.run_id,
                "artifact_schema_version": state.run_metadata.get("artifact_schema_version"),
                "results": state.challenger_retrieval_results,
            },
            "readjudication_deltas": {
                "run_id": state.run_id,
                "artifact_schema_version": state.run_metadata.get("artifact_schema_version"),
                "deltas": state.readjudication_deltas,
            },
            "cross_run_memory_snapshot": build_cross_run_memory_snapshot(
                run_id=state.run_id,
                hypotheses=hypotheses_artifact,
                final_result=final_result,
            ),
            "reused_prior_run_items": {
                "run_id": state.run_id,
                "artifact_schema_version": state.run_metadata.get("artifact_schema_version"),
                **(state.reused_prior_run_items or {}),
            },
            "carryover_unresolved_items": {
                "run_id": state.run_id,
                "artifact_schema_version": state.run_metadata.get("artifact_schema_version"),
                "items": carryover_items,
            },
            "cross_run_delta_summary": cross_run_delta_summary,
            "research_agenda": state.research_agenda,
            "agenda_items": agenda_artifacts["agenda_items"],
            "agenda_priority_scores": agenda_artifacts["agenda_priority_scores"],
            "program_summary": state.program_summary,
            "persistent_carryover_items": agenda_artifacts["persistent_carryover_items"],
            "top_priority_action_queue": agenda_artifacts["top_priority_action_queue"],
            "experiment_registry": experiment_artifacts["experiment_registry"],
            "experiment_items": experiment_artifacts["experiment_items"],
            "claim_status_protocol": experiment_artifacts["claim_status_protocol"],
            "upgrade_downgrade_rules": experiment_artifacts["upgrade_downgrade_rules"],
            "experiment_queue": experiment_artifacts["experiment_queue"],
            "experiment_program_summary": experiment_artifacts["experiment_program_summary"],
            "confidence_assessment_report": experiment_artifacts["confidence_assessment_report"],
            "cross_domain_synthesis_report": experiment_artifacts["cross_domain_synthesis_report"],
            "research_continuation_decision": experiment_artifacts["research_continuation_decision"],
            "mode_capability_manifest": mode_capability_manifest,
            "adapter_contract_results": adapter_contract_results,
            "structural_parity_report": structural_parity_report,
            "mode_quality_delta_report": mode_quality_delta_report,
            "real_mode_readiness_report": real_mode_readiness_report,
            "benchmark_corpus_manifest": {
                **benchmark_corpus_manifest,
                "run_id": state.run_id,
                "artifact_schema_version": state.run_metadata.get("artifact_schema_version"),
            },
            "benchmark_results": benchmark_results,
            "acceptance_gate_results": acceptance_gate_results,
            "promotion_decision_report": promotion_decision_report,
            "trust_signal_summary": trust_signal_summary,
            "adversarial_critic_report": state.adversarial_critic_report,
            "alternate_explanations": state.alternate_explanations,
            "anti_self_confirmation_report": state.anti_self_confirmation_report,
            "adversarial_score_summary": state.adversarial_score_summary,
            "winner_survival_report": state.winner_survival_report,
            "run_registry": {"run_id": state.run_id, "runs": [registry_preview_row]},
            "lifecycle_transition_log": lifecycle_transition_log,
            "resumability_report": resumability_report,
            "review_queue": {"run_id": state.run_id, "items": []},
            "review_packet": review_packet,
            "promotion_execution_report": promotion_execution_report,
            "operator_summary": {
                "total_runs": 0,
                "active_runs": [],
                "resumable_runs": [],
                "awaiting_review": [],
                "promotable_runs": [],
                "blocked_runs": [],
                "promoted_runs": [],
            },
            "final_result": final_result,
            "run_summary": summary,
            "replay_report": {
                "source_run_id": state.continuation_source_run_id or state.run_id,
                "replay_run_id": state.run_id,
                "replay_status": "replay_not_requested",
                "matched_artifacts": [],
                "drifted_artifacts": [],
                "replay_rationale": "no replay invocation requested for this run",
            },
            "recovery_report": {
                "run_id": state.run_id,
                "artifact_schema_version": state.run_metadata.get("artifact_schema_version"),
                "failure_modes": ["completed_without_interruption"],
                "recoverable_components": [],
                "resumed_components": list(state.resumed_stages),
                "regenerated_components": [*state.node_progress, "archivist"],
                "missing_artifacts": [],
                "recovery_summary": {
                    "what_failed": [],
                    "what_was_recoverable": [],
                    "what_was_resumed": list(state.resumed_stages),
                    "what_was_regenerated": [*state.node_progress, "archivist"],
                },
            },
            "artifact_bundle_manifest": {
                "run_id": state.run_id,
                "artifact_schema_version": state.run_metadata.get("artifact_schema_version"),
                "artifacts": [
                    {
                        "artifact_name": "placeholder",
                        "path": "",
                        "schema_version": None,
                        "created_at_utc": now_iso(),
                        "size_bytes": 0,
                        "sha256": None,
                        "required": False,
                        "lineage": {},
                        "exists": False,
                    }
                ],
                "required_count": 0,
                "tracked_count": 1,
            },
            "schema_version_registry": {
                "run_id": state.run_id,
                "artifact_schema_version": state.run_metadata.get("artifact_schema_version"),
                "required_artifacts": ["final_result"],
                "optional_artifacts": [],
                "registry": [
                    {
                        "artifact_name": "final_result",
                        "schema_version": state.run_metadata.get("artifact_schema_version"),
                        "required": True,
                    }
                ],
            },
            "performance_budget_report": {
                "run_id": state.run_id,
                "artifact_schema_version": state.run_metadata.get("artifact_schema_version"),
                "node_count": len(state.node_progress),
                "rounds_run": int(state.adaptive_reasoning_summary.get("rounds_run", 0) or 0),
                "evidence_count": len(state.evidence_package.get("evidence", [])),
                "artifact_count": len(expected_artifact_paths),
                "artifact_bundle_size_bytes": 0,
                "budget_limits": {},
                "budget_flags": {},
            },
            "release_readiness_report": {
                "run_id": state.run_id,
                "artifact_schema_version": state.run_metadata.get("artifact_schema_version"),
                "release_status": "release_candidate_only",
                "unresolved_blockers": [],
                "warnings": [],
                "replay_status": "replay_not_requested",
            },
        }
    )

    state.artifact_paths["hypotheses"] = write_run_artifact(artifacts_dir, state.run_id, "hypotheses", hypotheses_artifact)
    state.artifact_paths["evidence_package"] = write_run_artifact(
        artifacts_dir, state.run_id, "evidence_package", state.evidence_package
    )
    state.artifact_paths["synthesis"] = write_run_artifact(artifacts_dir, state.run_id, "synthesis", state.synthesis_output)
    state.artifact_paths["critique"] = write_run_artifact(artifacts_dir, state.run_id, "critique", state.critique_output)
    state.artifact_paths["evidence_gap_records"] = write_run_artifact(
        artifacts_dir,
        state.run_id,
        "evidence_gap_records",
        {
            "run_id": state.run_id,
            "artifact_schema_version": state.run_metadata.get("artifact_schema_version"),
            "records": state.evidence_gap_records,
        },
    )
    state.artifact_paths["followup_retrieval_results"] = write_run_artifact(
        artifacts_dir,
        state.run_id,
        "followup_retrieval_results",
        {
            "run_id": state.run_id,
            "artifact_schema_version": state.run_metadata.get("artifact_schema_version"),
            "results": state.followup_retrieval_results,
        },
    )
    state.artifact_paths["challenger_retrieval_results"] = write_run_artifact(
        artifacts_dir,
        state.run_id,
        "challenger_retrieval_results",
        {
            "run_id": state.run_id,
            "artifact_schema_version": state.run_metadata.get("artifact_schema_version"),
            "results": state.challenger_retrieval_results,
        },
    )
    state.artifact_paths["readjudication_deltas"] = write_run_artifact(
        artifacts_dir,
        state.run_id,
        "readjudication_deltas",
        {
            "run_id": state.run_id,
            "artifact_schema_version": state.run_metadata.get("artifact_schema_version"),
            "deltas": state.readjudication_deltas,
        },
    )
    cross_snapshot = build_cross_run_memory_snapshot(
        run_id=state.run_id,
        hypotheses=hypotheses_artifact,
        final_result=final_result,
    )
    state.artifact_paths["cross_run_memory_snapshot"] = write_run_artifact(
        artifacts_dir,
        state.run_id,
        "cross_run_memory_snapshot",
        cross_snapshot,
    )
    state.artifact_paths["reused_prior_run_items"] = write_run_artifact(
        artifacts_dir,
        state.run_id,
        "reused_prior_run_items",
        {
            "run_id": state.run_id,
            "artifact_schema_version": state.run_metadata.get("artifact_schema_version"),
            **(state.reused_prior_run_items or {}),
        },
    )
    state.artifact_paths["carryover_unresolved_items"] = write_run_artifact(
        artifacts_dir,
        state.run_id,
        "carryover_unresolved_items",
        {
            "run_id": state.run_id,
            "artifact_schema_version": state.run_metadata.get("artifact_schema_version"),
            "items": carryover_items,
        },
    )
    state.artifact_paths["cross_run_delta_summary"] = write_run_artifact(
        artifacts_dir,
        state.run_id,
        "cross_run_delta_summary",
        cross_run_delta_summary,
    )
    state.artifact_paths["research_agenda"] = write_run_artifact(
        artifacts_dir,
        state.run_id,
        "research_agenda",
        state.research_agenda,
    )
    state.artifact_paths["agenda_items"] = write_run_artifact(
        artifacts_dir,
        state.run_id,
        "agenda_items",
        agenda_artifacts["agenda_items"],
    )
    state.artifact_paths["agenda_priority_scores"] = write_run_artifact(
        artifacts_dir,
        state.run_id,
        "agenda_priority_scores",
        agenda_artifacts["agenda_priority_scores"],
    )
    state.artifact_paths["program_summary"] = write_run_artifact(
        artifacts_dir,
        state.run_id,
        "program_summary",
        state.program_summary,
    )
    state.artifact_paths["persistent_carryover_items"] = write_run_artifact(
        artifacts_dir,
        state.run_id,
        "persistent_carryover_items",
        agenda_artifacts["persistent_carryover_items"],
    )
    state.artifact_paths["top_priority_action_queue"] = write_run_artifact(
        artifacts_dir,
        state.run_id,
        "top_priority_action_queue",
        agenda_artifacts["top_priority_action_queue"],
    )
    state.artifact_paths["experiment_registry"] = write_run_artifact(
        artifacts_dir, state.run_id, "experiment_registry", experiment_artifacts["experiment_registry"]
    )
    state.artifact_paths["experiment_items"] = write_run_artifact(
        artifacts_dir, state.run_id, "experiment_items", experiment_artifacts["experiment_items"]
    )
    state.artifact_paths["claim_status_protocol"] = write_run_artifact(
        artifacts_dir, state.run_id, "claim_status_protocol", experiment_artifacts["claim_status_protocol"]
    )
    state.artifact_paths["upgrade_downgrade_rules"] = write_run_artifact(
        artifacts_dir, state.run_id, "upgrade_downgrade_rules", experiment_artifacts["upgrade_downgrade_rules"]
    )
    state.artifact_paths["experiment_queue"] = write_run_artifact(
        artifacts_dir, state.run_id, "experiment_queue", experiment_artifacts["experiment_queue"]
    )
    state.artifact_paths["experiment_program_summary"] = write_run_artifact(
        artifacts_dir, state.run_id, "experiment_program_summary", experiment_artifacts["experiment_program_summary"]
    )
    state.artifact_paths["confidence_assessment_report"] = write_run_artifact(
        artifacts_dir, state.run_id, "confidence_assessment_report", experiment_artifacts["confidence_assessment_report"]
    )
    state.artifact_paths["cross_domain_synthesis_report"] = write_run_artifact(
        artifacts_dir, state.run_id, "cross_domain_synthesis_report", experiment_artifacts["cross_domain_synthesis_report"]
    )
    state.artifact_paths["research_continuation_decision"] = write_run_artifact(
        artifacts_dir, state.run_id, "research_continuation_decision", experiment_artifacts["research_continuation_decision"]
    )
    state.artifact_paths["mode_capability_manifest"] = write_run_artifact(
        artifacts_dir, state.run_id, "mode_capability_manifest", mode_capability_manifest
    )
    state.artifact_paths["adapter_contract_results"] = write_run_artifact(
        artifacts_dir, state.run_id, "adapter_contract_results", adapter_contract_results
    )
    state.artifact_paths["structural_parity_report"] = write_run_artifact(
        artifacts_dir, state.run_id, "structural_parity_report", structural_parity_report
    )
    state.artifact_paths["mode_quality_delta_report"] = write_run_artifact(
        artifacts_dir, state.run_id, "mode_quality_delta_report", mode_quality_delta_report
    )
    state.artifact_paths["real_mode_readiness_report"] = write_run_artifact(
        artifacts_dir, state.run_id, "real_mode_readiness_report", real_mode_readiness_report
    )
    state.artifact_paths["benchmark_corpus_manifest"] = write_run_artifact(
        artifacts_dir,
        state.run_id,
        "benchmark_corpus_manifest",
        {
            **benchmark_corpus_manifest,
            "run_id": state.run_id,
            "artifact_schema_version": state.run_metadata.get("artifact_schema_version"),
        },
    )
    state.artifact_paths["benchmark_results"] = write_run_artifact(
        artifacts_dir, state.run_id, "benchmark_results", benchmark_results
    )
    state.artifact_paths["acceptance_gate_results"] = write_run_artifact(
        artifacts_dir, state.run_id, "acceptance_gate_results", acceptance_gate_results
    )
    state.artifact_paths["promotion_decision_report"] = write_run_artifact(
        artifacts_dir, state.run_id, "promotion_decision_report", promotion_decision_report
    )
    state.artifact_paths["trust_signal_summary"] = write_run_artifact(
        artifacts_dir, state.run_id, "trust_signal_summary", trust_signal_summary
    )
    state.artifact_paths["adversarial_critic_report"] = write_run_artifact(
        artifacts_dir, state.run_id, "adversarial_critic_report", state.adversarial_critic_report
    )
    state.artifact_paths["alternate_explanations"] = write_run_artifact(
        artifacts_dir, state.run_id, "alternate_explanations", state.alternate_explanations
    )
    state.artifact_paths["anti_self_confirmation_report"] = write_run_artifact(
        artifacts_dir, state.run_id, "anti_self_confirmation_report", state.anti_self_confirmation_report
    )
    state.artifact_paths["adversarial_score_summary"] = write_run_artifact(
        artifacts_dir, state.run_id, "adversarial_score_summary", state.adversarial_score_summary
    )
    state.artifact_paths["winner_survival_report"] = write_run_artifact(
        artifacts_dir, state.run_id, "winner_survival_report", state.winner_survival_report
    )
    run_registry_row = {
        "run_id": state.run_id,
        "project_id": state.project_id,
        "query": state.user_query,
        "lifecycle_state": final_lifecycle_state,
        "lifecycle_reason": lifecycle_transition_log.get("transitions", [{}])[-1].get("reason"),
        "mode_label": mode_capability_manifest.get("mode_label", "unknown"),
        "promotion_decision": promotion_decision_report.get("decision"),
        "review_status": review_packet.get("review_status"),
        "resumability_status": resumability_report.get("resumability_status"),
        "promotion_execution_status": promotion_execution_report.get("execution_status"),
        "promotion_constraint": ",".join(promotion_execution_report.get("constraints", [])) or None,
        "artifact_bundle_locations": dict(state.artifact_paths),
        "parent_run_lineage": list(parent_run_lineage),
    }
    run_registry_payload = update_run_registry(artifacts_dir=artifacts_dir, run_row=run_registry_row)
    review_queue_payload = {
        "schema": "review-queue-v1",
        "generated_at_utc": now_iso(),
        "items": [
            {
                "run_id": row.get("run_id"),
                "review_status": row.get("review_status"),
                "promotion_decision": row.get("promotion_decision"),
                "lifecycle_state": row.get("lifecycle_state"),
            }
            for row in run_registry_payload.get("runs", [])
            if row.get("review_status") == "queued"
        ],
    }
    operator_summary_payload = build_operator_summary(run_registry_payload)

    state.artifact_paths["lifecycle_transition_log"] = write_run_artifact(
        artifacts_dir, state.run_id, "lifecycle_transition_log", lifecycle_transition_log
    )
    state.artifact_paths["resumability_report"] = write_run_artifact(
        artifacts_dir, state.run_id, "resumability_report", resumability_report
    )
    state.artifact_paths["review_packet"] = write_run_artifact(artifacts_dir, state.run_id, "review_packet", review_packet)
    state.artifact_paths["promotion_execution_report"] = write_run_artifact(
        artifacts_dir, state.run_id, "promotion_execution_report", promotion_execution_report
    )
    Path(artifacts_dir).mkdir(parents=True, exist_ok=True)
    Path(artifacts_dir, "review_queue.json").write_text(json.dumps(review_queue_payload, indent=2), encoding="utf-8")
    Path(artifacts_dir, "operator_summary.json").write_text(json.dumps(operator_summary_payload, indent=2), encoding="utf-8")
    state.artifact_paths["run_registry"] = str(Path(artifacts_dir, "run_registry.json"))
    state.artifact_paths["review_queue"] = str(Path(artifacts_dir, "review_queue.json"))
    state.artifact_paths["operator_summary"] = str(Path(artifacts_dir, "operator_summary.json"))

    state.artifact_paths["final_result"] = write_run_artifact(artifacts_dir, state.run_id, "final_result", final_result)
    summary["artifact_paths"] = {**state.artifact_paths, "run_summary": expected_artifact_paths["run_summary"]}
    state.artifact_paths["run_summary"] = write_run_artifact(artifacts_dir, state.run_id, "run_summary", summary)

    validation_time_ms = 0

    registry_required = [
        name
        for name in artifact_versions().keys()
        if name not in {"artifact_bundle_manifest", "release_readiness_report"}
    ]
    schema_registry = build_schema_version_registry(
        run_id=state.run_id,
        artifact_schema_version=state.run_metadata.get("artifact_schema_version"),
        artifact_versions=artifact_versions(),
        required_artifacts=registry_required,
        optional_artifacts=["artifact_bundle_manifest", "release_readiness_report"],
    )
    state.artifact_paths["schema_version_registry"] = write_run_artifact(
        artifacts_dir, state.run_id, "schema_version_registry", schema_registry
    )

    replay_report = build_replay_report(
        source_run_id=state.continuation_source_run_id or state.run_id,
        replay_run_id=state.run_id,
        compared_artifacts=["hypotheses", "evidence_package", "synthesis", "final_result"],
        source_artifacts={},
        replay_artifacts={},
        blocked_reason="replay not requested for this run",
    )
    state.artifact_paths["replay_report"] = write_run_artifact(artifacts_dir, state.run_id, "replay_report", replay_report)

    recovery_report = build_recovery_report(
        run_id=state.run_id,
        artifact_schema_version=state.run_metadata.get("artifact_schema_version"),
        node_progress=[*state.node_progress, "archivist"],
        resumability_report=resumability_report,
        run_summary=summary,
    )
    state.artifact_paths["recovery_report"] = write_run_artifact(artifacts_dir, state.run_id, "recovery_report", recovery_report)

    performance_budget_report = build_performance_budget_report(
        run_id=state.run_id,
        artifact_schema_version=state.run_metadata.get("artifact_schema_version"),
        node_progress=[*state.node_progress, "archivist"],
        adaptive_reasoning_summary=state.adaptive_reasoning_summary,
        evidence_count=len(state.evidence_package.get("evidence", [])),
        artifact_paths=state.artifact_paths,
        replay_time_ms=replay_report.get("replay_time_ms"),
        validation_time_ms=validation_time_ms,
    )
    state.artifact_paths["performance_budget_report"] = write_run_artifact(
        artifacts_dir, state.run_id, "performance_budget_report", performance_budget_report
    )

    bundle_manifest = build_artifact_bundle_manifest(
        run_id=state.run_id,
        artifact_schema_version=state.run_metadata.get("artifact_schema_version"),
        artifact_paths={**state.artifact_paths, "artifact_bundle_manifest": expected_artifact_paths["artifact_bundle_manifest"]},
        schema_registry=schema_registry,
        lineage={
            "source_run_id": state.continuation_source_run_id,
            "bootstrap_source_run_ids": list((state.reused_prior_run_items or {}).get("source_run_ids", [])),
        },
    )
    state.artifact_paths["artifact_bundle_manifest"] = write_run_artifact(
        artifacts_dir, state.run_id, "artifact_bundle_manifest", bundle_manifest
    )
    manifest_integrity = evaluate_manifest_integrity(bundle_manifest)

    release_readiness_report = build_release_readiness_report(
        run_id=state.run_id,
        artifact_schema_version=state.run_metadata.get("artifact_schema_version"),
        integrity_ok=manifest_integrity.get("ok", False),
        benchmark_health=("healthy" if benchmark_results.get("pass_rate", 0) >= 0.7 else "degraded"),
        operator_state=final_lifecycle_state,
        replay_status=replay_report.get("replay_status", "replay_blocked"),
        recovery_report=recovery_report,
        schema_registry_ok=True,
        unresolved_blockers=list(manifest_integrity.get("missing_required_artifacts", [])) + list(
            manifest_integrity.get("checksum_mismatch_artifacts", [])
        ),
    )
    state.artifact_paths["release_readiness_report"] = write_run_artifact(
        artifacts_dir, state.run_id, "release_readiness_report", release_readiness_report
    )
    canonical_field_map = build_canonical_field_map(
        run_id=state.run_id,
        artifact_schema_version=state.run_metadata.get("artifact_schema_version"),
    )
    state.artifact_paths["canonical_field_map"] = write_run_artifact(
        artifacts_dir, state.run_id, "canonical_field_map", canonical_field_map
    )
    compatibility_check_report = build_compatibility_check_report(
        run_id=state.run_id,
        artifact_schema_version=state.run_metadata.get("artifact_schema_version"),
        artifacts=load_run_artifacts(artifacts_dir, state.run_id),
    )
    state.artifact_paths["compatibility_check_report"] = write_run_artifact(
        artifacts_dir, state.run_id, "compatibility_check_report", compatibility_check_report
    )
    operator_workflow_summary = build_operator_workflow_summary(
        run_id=state.run_id,
        artifact_schema_version=state.run_metadata.get("artifact_schema_version"),
        lifecycle_transition_log=lifecycle_transition_log,
        review_packet=review_packet,
        promotion_execution_report=promotion_execution_report,
        replay_report=replay_report,
        release_readiness_report=release_readiness_report,
    )
    state.artifact_paths["operator_workflow_summary"] = write_run_artifact(
        artifacts_dir, state.run_id, "operator_workflow_summary", operator_workflow_summary
    )
    release_candidate_report = build_release_candidate_report(
        run_id=state.run_id,
        artifact_schema_version=state.run_metadata.get("artifact_schema_version"),
        release_readiness_report=release_readiness_report,
        compatibility_check_report=compatibility_check_report,
        operator_workflow_summary=operator_workflow_summary,
        benchmark_results=benchmark_results,
        adversarial_score_summary=state.adversarial_score_summary,
        replay_report=replay_report,
        canonical_field_map=canonical_field_map,
    )
    state.artifact_paths["release_candidate_report"] = write_run_artifact(
        artifacts_dir, state.run_id, "release_candidate_report", release_candidate_report
    )

    summary["artifact_paths"] = dict(state.artifact_paths)
    state.artifact_paths["run_summary"] = write_run_artifact(artifacts_dir, state.run_id, "run_summary", summary)

    validation_started = time.perf_counter()
    validate_or_raise(load_run_artifacts(artifacts_dir, state.run_id))
    validation_time_ms = int((time.perf_counter() - validation_started) * 1000)
    performance_budget_report["validation_time_ms"] = validation_time_ms
    state.artifact_paths["performance_budget_report"] = write_run_artifact(
        artifacts_dir, state.run_id, "performance_budget_report", performance_budget_report
    )

    state.node_progress.append("archivist")

    file = out_dir / f"{archive_id}.json"
    payload = {
        "run_id": state.run_id,
        "selected_hypothesis_id": state.selected_hypothesis_id,
        "hypothesis_ranking": state.hypothesis_ranking,
        "selected_claim_ledger": selected_claim_ledger,
        "epistemic_scorecard": epistemic_scorecard,
        "claims": claims,
        "node_progress": state.node_progress,
        "artifacts": state.artifact_paths,
    }
    file.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    if tracer is not None:
        tracer.trace(
            "storage:archive_write",
            {
                "run_id": state.run_id,
                "archive_id": archive_id,
                "path": str(file),
                "artifact_paths": state.artifact_paths,
            },
        )

    return state
