from __future__ import annotations

from services.eval.benchmark_governance import (
    build_promotion_decision_report,
    build_trust_signal_summary,
    compare_benchmark_bundles,
    evaluate_acceptance_gates,
    evaluate_benchmark_corpus,
    load_benchmark_corpus,
    validate_acceptance_gate_results,
    validate_benchmark_results,
    validate_promotion_decision_report,
    validate_trust_signal_summary,
)


def _artifacts() -> dict[str, dict]:
    return {
        "final_result": {
            "run_id": "run-bench",
            "selected_claim_ledger": [
                {"verdict": "supported", "confidence": 0.72, "coverage_score": 0.8, "contradiction_severity": "minor"},
                {"verdict": "unresolved", "confidence": 0.42, "coverage_score": 0.31, "contradiction_severity": "moderate"},
            ],
            "epistemic_scorecard": {
                "selected_claim_verdicts": [{"verdict": "supported"}, {"verdict": "unresolved"}],
            },
            "adaptive_reasoning_summary": {"rounds_run": 2, "max_rounds": 3, "stop_rules_fired": ["stability"]},
        },
        "research_agenda": {"agenda_item_ids": ["a1"], "top_priority_action_queue": ["a1"]},
        "agenda_items": {"items": [{"agenda_item_id": "a1"}]},
        "agenda_priority_scores": {"scores": [{"agenda_item_id": "a1", "score_components": {"final_score": 0.8}}]},
        "structural_parity_report": {"status": "ok"},
        "mode_capability_manifest": {"mode_label": "fallback"},
        "real_mode_readiness_report": {"readiness": "fallback_only"},
    }


def test_benchmark_corpus_loading_and_governance_flow() -> None:
    corpus = load_benchmark_corpus("benchmarks/corpus/phase2j_elite_benchmark_corpus.json")
    artifacts = _artifacts()
    bench = evaluate_benchmark_corpus(corpus_manifest=corpus, artifacts=artifacts)
    gates = evaluate_acceptance_gates(artifacts=artifacts, benchmark_results=bench, artifact_validation_errors=[])
    trust = build_trust_signal_summary(artifacts=artifacts, benchmark_results=bench, gate_results=gates)
    decision = build_promotion_decision_report(
        artifacts=artifacts,
        benchmark_results=bench,
        gate_results=gates,
        trust_signals=trust,
    )

    assert bench["case_count"] >= 6
    assert validate_benchmark_results(bench) == []
    assert validate_acceptance_gate_results(gates) == []
    assert validate_trust_signal_summary(trust) == []
    assert validate_promotion_decision_report(decision) == []
    assert decision["decision"] in {"fallback_only_promotable", "review_required", "blocked"}


def test_compare_benchmark_bundle_reports_regression() -> None:
    left = {
        "run_id": "left",
        "benchmark_results": {"family_summary": [{"family": "reasoning_quality", "pass_rate": 1.0}]},
        "acceptance_gate_results": {"gates": [{"gate_id": "g1", "pass": True}], "failed_gate_ids": []},
        "promotion_decision_report": {"decision": "promotable"},
        "trust_signal_summary": {"confidence_discipline_score": 1.0},
    }
    right = {
        "run_id": "right",
        "benchmark_results": {"family_summary": [{"family": "reasoning_quality", "pass_rate": 0.5}]},
        "acceptance_gate_results": {"gates": [{"gate_id": "g1", "pass": False}], "failed_gate_ids": ["g1"]},
        "promotion_decision_report": {"decision": "blocked"},
        "trust_signal_summary": {"confidence_discipline_score": 0.5},
    }
    report = compare_benchmark_bundles(left, right)
    assert "g1" in report["gate_regressions"]
    assert report["promotion_status_change"]["changed"] is True
