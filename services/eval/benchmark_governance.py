from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PROMOTION_STATUSES = {"promotable", "review_required", "blocked", "fallback_only_promotable"}
BENCHMARK_FAMILIES = {
    "reasoning_quality",
    "adjudication_verdict",
    "contradiction_coverage",
    "adaptive_retrieval_convergence",
    "research_agenda_next_action",
    "mode_parity_consistency",
}


@dataclass
class BenchmarkEvaluationError:
    artifact: str
    message: str


def load_benchmark_corpus(path: str | Path) -> dict[str, Any]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    errors = validate_benchmark_corpus_manifest(payload)
    if errors:
        detail = "; ".join(errors)
        raise ValueError(f"Invalid benchmark corpus manifest: {detail}")
    return payload


def validate_benchmark_corpus_manifest(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not isinstance(payload.get("corpus_id"), str) or not payload.get("corpus_id"):
        errors.append("corpus_id must be a non-empty string")
    cases = payload.get("cases")
    if not isinstance(cases, list) or not cases:
        errors.append("cases must be a non-empty list")
        return errors
    seen_ids: set[str] = set()
    for idx, case in enumerate(cases):
        if not isinstance(case, dict):
            errors.append(f"cases[{idx}] must be an object")
            continue
        for key in ("case_id", "family", "description", "inputs", "expected_outcomes", "expected_thresholds", "severity"):
            if key not in case:
                errors.append(f"cases[{idx}] missing {key}")
        case_id = str(case.get("case_id", ""))
        if case_id in seen_ids:
            errors.append(f"duplicate case_id {case_id}")
        seen_ids.add(case_id)
        family = case.get("family")
        if family not in BENCHMARK_FAMILIES:
            errors.append(f"cases[{idx}].family must be one of {sorted(BENCHMARK_FAMILIES)}")
        if case.get("severity") not in {"low", "medium", "high", "critical"}:
            errors.append(f"cases[{idx}].severity must be low/medium/high/critical")
        if not isinstance(case.get("inputs"), dict):
            errors.append(f"cases[{idx}].inputs must be an object")
        if not isinstance(case.get("expected_outcomes"), dict):
            errors.append(f"cases[{idx}].expected_outcomes must be an object")
        if not isinstance(case.get("expected_thresholds"), dict):
            errors.append(f"cases[{idx}].expected_thresholds must be an object")
    return errors


def _safe_div(numerator: float, denominator: float) -> float:
    if denominator <= 0:
        return 0.0
    return numerator / denominator


def _metric_pack(artifacts: dict[str, dict[str, Any]]) -> dict[str, float]:
    final = artifacts.get("final_result", {})
    scorecard = final.get("epistemic_scorecard", {})
    ledger = list(final.get("selected_claim_ledger", []))
    adaptive = final.get("adaptive_reasoning_summary", {})
    agenda_items = artifacts.get("agenda_items", {}).get("items", [])
    agenda_scores = artifacts.get("agenda_priority_scores", {}).get("scores", [])
    research_agenda = artifacts.get("research_agenda", {})
    parity_status = artifacts.get("structural_parity_report", {}).get("status")
    mode_label = artifacts.get("mode_capability_manifest", {}).get("mode_label", "unknown")
    readiness = artifacts.get("real_mode_readiness_report", {}).get("readiness", "fallback_only")

    unsupported_high_conf = 0
    unresolved_low_coverage = 0
    unresolved_low_coverage_disciplined = 0
    contradiction_handled = 0
    for claim in ledger:
        verdict = str(claim.get("verdict", "unresolved"))
        confidence = float(claim.get("confidence", claim.get("evidence_balance", 0.0)))
        coverage = float(claim.get("coverage_score", 0.0))
        contradiction = str(claim.get("contradiction_severity", "none"))
        if verdict == "unsupported" and confidence > 0.55:
            unsupported_high_conf += 1
        if verdict == "unresolved" and coverage < 0.45:
            unresolved_low_coverage += 1
            if confidence <= 0.55:
                unresolved_low_coverage_disciplined += 1
        if contradiction in {"major", "moderate"} and verdict in {"unresolved", "unsupported", "mixed"}:
            contradiction_handled += 1

    total_claims = max(len(ledger), 1)
    rounds_run = int(adaptive.get("rounds_run", 0))
    max_rounds = int(adaptive.get("max_rounds", 0))
    stop_rules = adaptive.get("stop_rules_fired", [])
    stop_hit = 1.0 if isinstance(stop_rules, list) and bool(stop_rules) else 0.0

    score_verdicts = list(scorecard.get("selected_claim_verdicts", []))
    supported_or_mixed = sum(1 for row in score_verdicts if row.get("verdict") in {"supported", "mixed"})
    unresolved = sum(1 for row in score_verdicts if row.get("verdict") == "unresolved")

    agenda_ids = set(research_agenda.get("agenda_item_ids", []))
    score_ids = {row.get("agenda_item_id") for row in agenda_scores if isinstance(row, dict)}
    queue = research_agenda.get("top_priority_action_queue", [])
    queue_ok = int(isinstance(queue, list) and len(queue) <= 5)
    agenda_consistency = 1.0 if agenda_ids and agenda_ids == score_ids else 0.0
    parity_ok = 1.0 if parity_status == "ok" else 0.0

    return {
        "reasoning_supported_or_mixed_rate": round(_safe_div(supported_or_mixed, max(len(score_verdicts), 1)), 4),
        "unsupported_high_confidence_rate": round(_safe_div(unsupported_high_conf, total_claims), 4),
        "contradiction_handling_score": round(_safe_div(contradiction_handled, total_claims), 4),
        "unresolved_item_discipline_score": round(
            _safe_div(unresolved_low_coverage_disciplined, max(unresolved_low_coverage, 1)),
            4,
        ),
        "unresolved_claim_rate": round(_safe_div(unresolved, max(len(score_verdicts), 1)), 4),
        "adaptive_convergence_score": round(
            1.0 if (rounds_run > 0 and (max_rounds == 0 or rounds_run <= max_rounds) and stop_hit > 0.0) else 0.0,
            4,
        ),
        "adaptive_rounds_run": float(rounds_run),
        "agenda_quality_score": round(
            0.5 * agenda_consistency + 0.3 * queue_ok + 0.2 * (1.0 if len(agenda_items) > 0 else 0.0),
            4,
        ),
        "mode_parity_confidence": round(
            0.6 * parity_ok + 0.4 * (1.0 if mode_label != "real" or readiness != "fallback_only" else 0.7),
            4,
        ),
    }


def _threshold_pass(observed: float, thresholds: dict[str, Any]) -> tuple[bool, str]:
    checks: list[bool] = []
    rationale: list[str] = []
    if "min" in thresholds:
        expected = float(thresholds["min"])
        passed = observed >= expected
        checks.append(passed)
        rationale.append(f"observed {observed:.4f} >= min {expected:.4f}: {passed}")
    if "max" in thresholds:
        expected = float(thresholds["max"])
        passed = observed <= expected
        checks.append(passed)
        rationale.append(f"observed {observed:.4f} <= max {expected:.4f}: {passed}")
    if "equals" in thresholds:
        expected = float(thresholds["equals"])
        passed = abs(observed - expected) < 1e-9
        checks.append(passed)
        rationale.append(f"observed {observed:.4f} == equals {expected:.4f}: {passed}")
    return (all(checks) if checks else False), "; ".join(rationale)


def evaluate_benchmark_corpus(
    *,
    corpus_manifest: dict[str, Any],
    artifacts: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    metrics = _metric_pack(artifacts)
    case_results: list[dict[str, Any]] = []
    family_total: dict[str, int] = {}
    family_passed: dict[str, int] = {}

    for case in corpus_manifest.get("cases", []):
        metric_name = str(case.get("inputs", {}).get("metric", ""))
        observed = float(metrics.get(metric_name, 0.0))
        passed, rationale = _threshold_pass(observed, case.get("expected_thresholds", {}))
        family = str(case.get("family"))
        family_total[family] = family_total.get(family, 0) + 1
        family_passed[family] = family_passed.get(family, 0) + int(passed)
        case_results.append(
            {
                "case_id": case.get("case_id"),
                "family": family,
                "severity": case.get("severity"),
                "description": case.get("description"),
                "expected_outcomes": case.get("expected_outcomes"),
                "threshold": case.get("expected_thresholds"),
                "observed_value": round(observed, 4),
                "pass": passed,
                "status": "pass" if passed else "fail",
                "rationale": rationale,
            }
        )

    family_summary = [
        {
            "family": family,
            "passed": family_passed.get(family, 0),
            "total": total,
            "pass_rate": round(_safe_div(family_passed.get(family, 0), max(total, 1)), 4),
        }
        for family, total in sorted(family_total.items())
    ]
    total = len(case_results)
    passed = sum(1 for case in case_results if case["pass"])
    return {
        "run_id": artifacts.get("final_result", {}).get("run_id"),
        "corpus_id": corpus_manifest.get("corpus_id"),
        "corpus_version": corpus_manifest.get("corpus_version"),
        "case_count": total,
        "pass_count": passed,
        "pass_rate": round(_safe_div(passed, max(total, 1)), 4),
        "family_summary": family_summary,
        "case_results": case_results,
        "derived_metrics": metrics,
    }


def evaluate_acceptance_gates(
    *,
    artifacts: dict[str, dict[str, Any]],
    benchmark_results: dict[str, Any],
    artifact_validation_errors: list[BenchmarkEvaluationError] | None = None,
) -> dict[str, Any]:
    metrics = benchmark_results.get("derived_metrics", {})
    errors = artifact_validation_errors or []
    unresolved_sanity = metrics.get("unresolved_item_discipline_score", 0.0)
    parity_status = artifacts.get("structural_parity_report", {}).get("status", "failed")
    agenda_quality = metrics.get("agenda_quality_score", 0.0)
    convergence = metrics.get("adaptive_convergence_score", 0.0)
    gate_rows = [
        _gate(
            gate_id="artifact_integrity_gate",
            threshold={"equals": 0},
            observed_value=len(errors),
            rationale="no artifact contract violations expected",
        ),
        _gate(
            gate_id="benchmark_pass_rate_gate",
            threshold={"min": 0.8},
            observed_value=float(benchmark_results.get("pass_rate", 0.0)),
            rationale="at least 80% benchmark cases should pass",
        ),
        _gate(
            gate_id="unsupported_high_confidence_gate",
            threshold={"max": 0.0},
            observed_value=float(metrics.get("unsupported_high_confidence_rate", 1.0)),
            rationale="unsupported claims should not keep high confidence",
        ),
        _gate(
            gate_id="unresolved_low_coverage_sanity_gate",
            threshold={"min": 0.8},
            observed_value=float(unresolved_sanity),
            rationale="low-coverage unresolved claims should remain conservative",
        ),
        _gate(
            gate_id="structural_parity_gate",
            threshold={"equals": 1.0},
            observed_value=1.0 if parity_status == "ok" else 0.0,
            rationale="mode parity structural report must remain ok",
        ),
        _gate(
            gate_id="agenda_consistency_gate",
            threshold={"min": 0.75},
            observed_value=float(agenda_quality),
            rationale="agenda artifacts should remain consistent and actionable",
        ),
        _gate(
            gate_id="convergence_sanity_gate",
            threshold={"min": 1.0},
            observed_value=float(convergence),
            rationale="adaptive reasoning should stop with bounded convergence signal",
        ),
    ]
    failed = [row["gate_id"] for row in gate_rows if not row["pass"]]
    return {
        "run_id": artifacts.get("final_result", {}).get("run_id"),
        "gate_count": len(gate_rows),
        "failed_gate_ids": failed,
        "all_passed": not failed,
        "gates": gate_rows,
    }


def _gate(*, gate_id: str, threshold: dict[str, Any], observed_value: float, rationale: str) -> dict[str, Any]:
    passed, detail = _threshold_pass(float(observed_value), threshold)
    return {
        "gate_id": gate_id,
        "status": "pass" if passed else "fail",
        "threshold": threshold,
        "observed_value": round(float(observed_value), 4),
        "pass": passed,
        "rationale": f"{rationale}; {detail}",
    }


def build_trust_signal_summary(
    *,
    artifacts: dict[str, dict[str, Any]],
    benchmark_results: dict[str, Any],
    gate_results: dict[str, Any],
) -> dict[str, Any]:
    metrics = benchmark_results.get("derived_metrics", {})
    reliability = benchmark_results.get("pass_rate", 0.0)
    confidence_discipline = 1.0 - float(metrics.get("unsupported_high_confidence_rate", 1.0))
    contradiction = float(metrics.get("contradiction_handling_score", 0.0))
    unresolved = float(metrics.get("unresolved_item_discipline_score", 0.0))
    agenda = float(metrics.get("agenda_quality_score", 0.0))
    parity = float(metrics.get("mode_parity_confidence", 0.0))
    gate_health = 1.0 - _safe_div(len(gate_results.get("failed_gate_ids", [])), max(gate_results.get("gate_count", 1), 1))
    return {
        "run_id": artifacts.get("final_result", {}).get("run_id"),
        "confidence_discipline_score": round(confidence_discipline, 4),
        "contradiction_handling_score": round(contradiction, 4),
        "unresolved_item_discipline_score": round(unresolved, 4),
        "agenda_quality_score": round(agenda, 4),
        "mode_parity_confidence": round(parity, 4),
        "benchmark_reliability_summary": {
            "pass_rate": round(float(reliability), 4),
            "gate_health_score": round(float(gate_health), 4),
            "family_summary": benchmark_results.get("family_summary", []),
        },
    }


def build_promotion_decision_report(
    *,
    artifacts: dict[str, dict[str, Any]],
    benchmark_results: dict[str, Any],
    gate_results: dict[str, Any],
    trust_signals: dict[str, Any],
) -> dict[str, Any]:
    failed = set(gate_results.get("failed_gate_ids", []))
    mode_label = artifacts.get("mode_capability_manifest", {}).get("mode_label", "unknown")
    readiness = artifacts.get("real_mode_readiness_report", {}).get("readiness", "fallback_only")
    reliability = float(trust_signals.get("benchmark_reliability_summary", {}).get("pass_rate", 0.0))

    if {"artifact_integrity_gate", "structural_parity_gate"} & failed:
        decision = "blocked"
        rationale = "blocked due to integrity or parity gate failure"
    elif failed:
        decision = "review_required"
        rationale = "one or more acceptance gates failed"
    elif mode_label == "fallback" or readiness == "fallback_only":
        decision = "fallback_only_promotable"
        rationale = "all gates passed, but runtime capability remains fallback"
    elif reliability >= 0.85:
        decision = "promotable"
        rationale = "all gates passed with high benchmark reliability"
    else:
        decision = "review_required"
        rationale = "gates passed but reliability did not reach promotable threshold"

    return {
        "run_id": artifacts.get("final_result", {}).get("run_id"),
        "decision": decision,
        "status": decision,
        "evidence": {
            "benchmark_pass_rate": benchmark_results.get("pass_rate"),
            "failed_gate_ids": sorted(failed),
            "confidence_discipline_score": trust_signals.get("confidence_discipline_score"),
            "mode_label": mode_label,
            "readiness": readiness,
        },
        "justification": rationale,
    }


def compare_benchmark_bundles(left: dict[str, Any], right: dict[str, Any]) -> dict[str, Any]:
    left_gates = {row.get("gate_id"): row for row in left.get("acceptance_gate_results", {}).get("gates", []) if isinstance(row, dict)}
    right_gates = {row.get("gate_id"): row for row in right.get("acceptance_gate_results", {}).get("gates", []) if isinstance(row, dict)}
    regressions = []
    for gate_id in sorted(set(left_gates) | set(right_gates)):
        left_pass = bool(left_gates.get(gate_id, {}).get("pass", False))
        right_pass = bool(right_gates.get(gate_id, {}).get("pass", False))
        if left_pass and not right_pass:
            regressions.append(gate_id)
    left_family = {row.get("family"): row for row in left.get("benchmark_results", {}).get("family_summary", []) if isinstance(row, dict)}
    right_family = {
        row.get("family"): row for row in right.get("benchmark_results", {}).get("family_summary", []) if isinstance(row, dict)
    }
    family_regressions = []
    for family in sorted(set(left_family) | set(right_family)):
        l_pass = float(left_family.get(family, {}).get("pass_rate", 0.0))
        r_pass = float(right_family.get(family, {}).get("pass_rate", 0.0))
        if r_pass + 1e-9 < l_pass:
            family_regressions.append({"family": family, "left_pass_rate": l_pass, "right_pass_rate": r_pass})
    left_trust = left.get("trust_signal_summary", {})
    right_trust = right.get("trust_signal_summary", {})
    trust_drift = {
        key: round(float(right_trust.get(key, 0.0)) - float(left_trust.get(key, 0.0)), 4)
        for key in (
            "confidence_discipline_score",
            "contradiction_handling_score",
            "unresolved_item_discipline_score",
            "agenda_quality_score",
            "mode_parity_confidence",
        )
    }
    left_decision = left.get("promotion_decision_report", {}).get("decision")
    right_decision = right.get("promotion_decision_report", {}).get("decision")
    right_failed = set(right.get("acceptance_gate_results", {}).get("failed_gate_ids", []))
    left_failed = set(left.get("acceptance_gate_results", {}).get("failed_gate_ids", []))
    return {
        "left_run_id": left.get("run_id"),
        "right_run_id": right.get("run_id"),
        "gate_regressions": regressions,
        "benchmark_family_regressions": family_regressions,
        "trust_score_drift": trust_drift,
        "promotion_status_change": {"left": left_decision, "right": right_decision, "changed": left_decision != right_decision},
        "new_blockers": sorted(right_failed - left_failed),
    }


def validate_benchmark_results(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not isinstance(payload.get("case_results"), list):
        errors.append("case_results must be a list")
    if not isinstance(payload.get("family_summary"), list):
        errors.append("family_summary must be a list")
    if "pass_rate" not in payload:
        errors.append("pass_rate is required")
    return errors


def validate_acceptance_gate_results(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    gates = payload.get("gates")
    if not isinstance(gates, list) or not gates:
        errors.append("gates must be a non-empty list")
        return errors
    for idx, gate in enumerate(gates):
        for field in ("gate_id", "status", "threshold", "observed_value", "pass", "rationale"):
            if field not in gate:
                errors.append(f"gates[{idx}] missing {field}")
    return errors


def validate_promotion_decision_report(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if payload.get("decision") not in PROMOTION_STATUSES:
        errors.append(f"decision must be one of {sorted(PROMOTION_STATUSES)}")
    if not isinstance(payload.get("evidence"), dict):
        errors.append("evidence must be an object")
    if not payload.get("justification"):
        errors.append("justification is required")
    return errors


def validate_trust_signal_summary(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    for key in (
        "confidence_discipline_score",
        "contradiction_handling_score",
        "unresolved_item_discipline_score",
        "agenda_quality_score",
        "mode_parity_confidence",
    ):
        if not isinstance(payload.get(key), (float, int)):
            errors.append(f"{key} must be numeric")
    if not isinstance(payload.get("benchmark_reliability_summary"), dict):
        errors.append("benchmark_reliability_summary must be an object")
    return errors
