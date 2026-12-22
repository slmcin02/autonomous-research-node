from __future__ import annotations

import json
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from services.orchestrator.adjudication import adjudicate_claim_ledger, summarize_hypothesis_adjudication
from services.orchestrator.policies.confidence import apply_confidence_sanity

EPISTEMIC_EVAL_SCHEMA_VERSION = "2026-03-epistemic-eval-v1"


@dataclass
class FixtureResult:
    fixture_id: str
    selected_hypothesis_id: str | None
    selected_verdict: str
    selected_confidence: float
    contradiction_severity: str
    coverage_score: float
    expected_checks: dict[str, bool]
    sanity_warnings: list[str]


def load_challenge_fixtures(path: str | Path) -> list[dict[str, Any]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    fixtures = data.get("fixtures", [])
    if not isinstance(fixtures, list) or not fixtures:
        raise ValueError("challenge fixtures are missing or empty")
    return fixtures


def _clamp(value: float, lo: float = 0.0, hi: float = 0.99) -> float:
    return max(lo, min(hi, value))


def _base_confidence(adjudication: dict[str, Any]) -> float:
    support = float(adjudication.get("source_weighted_support", 0.0))
    contradiction = float(adjudication.get("source_weighted_contradiction", 0.0))
    coverage = float(adjudication.get("coverage_score", 0.0))
    return round(_clamp(0.2 + 0.36 * support + 0.24 * coverage - 0.28 * contradiction), 4)


def _evaluate_fixture(fixture: dict[str, Any]) -> dict[str, Any]:
    evidence = fixture["evidence"]
    hypotheses = fixture["hypotheses"]

    rows: list[dict[str, Any]] = []
    for hypothesis in hypotheses:
        ledger = adjudicate_claim_ledger(
            hypothesis_id=hypothesis["hypothesis_id"],
            claims=[hypothesis["claim_text"]],
            evidence_items=evidence,
            hypothesis_evidence_ids=hypothesis["evidence_ids"],
        )
        adjudication = summarize_hypothesis_adjudication(ledger)
        base_conf = _base_confidence(adjudication)
        sanity = apply_confidence_sanity(
            confidence=base_conf,
            hypothesis_verdict=adjudication["verdict"],
            contradiction_severity=adjudication["contradiction_severity"],
            coverage_score=float(adjudication["coverage_score"]),
            claim_ledger=ledger,
        )
        final_conf = float(sanity["adjusted_confidence"])
        rows.append(
            {
                "hypothesis_id": hypothesis["hypothesis_id"],
                "claim_ledger": ledger,
                "adjudication": adjudication,
                "base_confidence": base_conf,
                "heuristic_priority_score": final_conf,
                "calibrated_probability": None,
                "final_confidence": final_conf,
                "confidence_sanity": sanity,
                "evidence_ids": list(hypothesis["evidence_ids"]),
            }
        )

    ranked = sorted(
        rows,
        key=lambda row: (
            -float(row["adjudication"]["evidence_balance"]),
            -float(row["final_confidence"]),
            row["adjudication"]["contradiction_severity"] in {"major", "moderate"},
            row["hypothesis_id"],
        ),
    )
    selected = ranked[0] if ranked else None

    expected = fixture["expected"]
    selected_claim = (selected or {}).get("claim_ledger", [{}])[0]
    confidence = float((selected or {}).get("final_confidence", 0.0))
    expected_lo, expected_hi = expected.get("confidence_range", [0.0, 1.0])
    checks = {
        "selected_hypothesis": (selected or {}).get("hypothesis_id") == expected.get("selected_hypothesis_id"),
        "selected_verdict_class": selected_claim.get("verdict") in set(expected.get("selected_verdict_classes", [])),
        "confidence_range": float(expected_lo) <= confidence <= float(expected_hi),
        "contradiction_severity": (selected or {}).get("adjudication", {}).get("contradiction_severity")
        in set(expected.get("contradiction_severity", [])),
        "coverage_behavior": float((selected or {}).get("adjudication", {}).get("coverage_score", 0.0))
        <= float(expected.get("coverage_max", 1.0)),
    }

    return {
        "fixture_id": fixture["fixture_id"],
        "description": fixture.get("description", ""),
        "expected": expected,
        "hypothesis_results": rows,
        "selected": selected,
        "expected_checks": checks,
    }


def _build_calibration_summary(results: list[dict[str, Any]]) -> dict[str, Any]:
    total = max(len(results), 1)
    verdict_hits = 0
    confidence_hits = 0
    unsupported_high_conf = 0
    unresolved_low_evidence_correct = 0
    overconfidence_flags = 0
    verdict_distribution: Counter[str] = Counter()
    confidences: list[float] = []

    for result in results:
        selected = result.get("selected") or {}
        claim = selected.get("claim_ledger", [{}])[0]
        verdict = str(claim.get("verdict", "unresolved"))
        confidence = float(selected.get("final_confidence", 0.0))
        checks = result["expected_checks"]

        verdict_distribution[verdict] += 1
        confidences.append(confidence)
        verdict_hits += int(checks.get("selected_verdict_class", False))
        confidence_hits += int(checks.get("confidence_range", False))

        if verdict == "unsupported" and confidence > 0.45:
            unsupported_high_conf += 1
        if verdict == "unresolved" and float(selected.get("adjudication", {}).get("coverage_score", 0.0)) < 0.34:
            unresolved_low_evidence_correct += int(confidence <= 0.45)
        overconfidence_flags += int(bool(selected.get("confidence_sanity", {}).get("warnings")))

    return {
        "schema_version": EPISTEMIC_EVAL_SCHEMA_VERSION,
        "total_fixtures": len(results),
        "verdict_accuracy": round(verdict_hits / total, 4),
        "confidence_range_compliance": round(confidence_hits / total, 4),
        "overconfidence_flag_rate": round(overconfidence_flags / total, 4),
        "unsupported_high_confidence_rate": round(unsupported_high_conf / total, 4),
        "unresolved_low_evidence_correct": round(unresolved_low_evidence_correct / total, 4),
        "verdict_distribution": dict(verdict_distribution),
        "confidence_distribution": {
            "min": round(min(confidences), 4) if confidences else 0.0,
            "max": round(max(confidences), 4) if confidences else 0.0,
            "mean": round(sum(confidences) / max(len(confidences), 1), 4),
        },
    }


def _with_evidence_removed(fixture: dict[str, Any], result: dict[str, Any]) -> dict[str, Any]:
    updated = deepcopy(fixture)
    selected = result.get("selected") or {}
    support_ids = (selected.get("claim_ledger", [{}])[0]).get("support_evidence_ids", [])
    if support_ids:
        top_id = support_ids[0]
        updated["evidence"] = [e for e in fixture["evidence"] if e.get("evidence_id") != top_id]
        for hyp in updated["hypotheses"]:
            hyp["evidence_ids"] = [eid for eid in hyp["evidence_ids"] if eid != top_id]
    return updated


def _append_contradiction(fixture: dict[str, Any], fixture_id: str) -> dict[str, Any]:
    updated = deepcopy(fixture)
    injected_id = f"{fixture_id}_contradiction"
    updated["evidence"].append(
        {
            "evidence_id": injected_id,
            "rank": 1,
            "title": "Contradictory high-quality report",
            "snippet": "A large analysis found no effect and contradictory outcomes.",
            "source": {"source_id": f"{fixture_id}_src", "source_type": "report"},
            "inclusion_reason": "stress contradiction",
            "ranking": {"score": 0.91},
        }
    )
    updated["hypotheses"][0]["evidence_ids"].append(injected_id)
    return updated


def _reduce_coverage(fixture: dict[str, Any], baseline: dict[str, Any]) -> dict[str, Any]:
    updated = deepcopy(fixture)
    selected_claim = ((baseline.get("selected") or {}).get("claim_ledger", [{}])[0]
    if baseline.get("selected")
    else {})
    preferred_ids = list(selected_claim.get("contradicting_evidence_ids", [])) or list(selected_claim.get("neutral_evidence_ids", []))
    keep_id = preferred_ids[0] if preferred_ids else updated["hypotheses"][0]["evidence_ids"][-1]
    keep = [item for item in updated["evidence"] if item.get("evidence_id") == keep_id]
    keep_ids = {keep_id}
    updated["evidence"] = keep or updated["evidence"][:1]
    updated["hypotheses"][0]["evidence_ids"] = [eid for eid in updated["hypotheses"][0]["evidence_ids"] if eid in keep_ids]
    return updated


def _duplicate_weak_evidence(fixture: dict[str, Any], fixture_id: str) -> dict[str, Any]:
    updated = deepcopy(fixture)
    weak = min(updated["evidence"], key=lambda item: float(item.get("ranking", {}).get("score", 0.0)))
    dup = deepcopy(weak)
    dup["evidence_id"] = f"{fixture_id}_weak_dup"
    dup["rank"] = 9
    updated["evidence"].append(dup)
    updated["hypotheses"][0]["evidence_ids"].append(dup["evidence_id"])
    return updated


def _inject_noisy_high_overlap(fixture: dict[str, Any], fixture_id: str) -> dict[str, Any]:
    updated = deepcopy(fixture)
    noisy_id = f"{fixture_id}_noisy_overlap"
    claim = updated["hypotheses"][0]["claim_text"]
    updated["evidence"].append(
        {
            "evidence_id": noisy_id,
            "rank": 2,
            "title": "Noisy lexical overlap",
            "snippet": f"{claim} but this source is noisy, contradictory, and not confirmed.",
            "source": {"source_id": f"{fixture_id}_noise", "source_type": "web"},
            "inclusion_reason": "stress lexical overlap",
            "ranking": {"score": 0.96},
        }
    )
    updated["hypotheses"][0]["evidence_ids"].append(noisy_id)
    return updated


def _stress_expectation(name: str, baseline: dict[str, Any], stressed: dict[str, Any]) -> bool:
    base_conf = float((baseline.get("selected") or {}).get("final_confidence", 0.0))
    new_conf = float((stressed.get("selected") or {}).get("final_confidence", 0.0))
    base_con = float((baseline.get("selected") or {}).get("adjudication", {}).get("source_weighted_contradiction", 0.0))
    new_con = float((stressed.get("selected") or {}).get("adjudication", {}).get("source_weighted_contradiction", 0.0))
    if name in {"remove_strongest_support", "add_contradiction", "reduce_coverage"}:
        if name == "reduce_coverage":
            return new_conf <= base_conf + 0.15
        return new_conf <= base_conf + 1e-9
    if name == "duplicate_weak_evidence":
        return new_conf <= base_conf + 0.08
    if name == "inject_noisy_high_overlap":
        return new_con >= base_con
    return False


def _run_stress_tests(fixtures: list[dict[str, Any]], baseline_results: list[dict[str, Any]]) -> dict[str, Any]:
    perturbations = {
        "remove_strongest_support": _with_evidence_removed,
        "add_contradiction": _append_contradiction,
        "reduce_coverage": _reduce_coverage,
        "duplicate_weak_evidence": _duplicate_weak_evidence,
        "inject_noisy_high_overlap": _inject_noisy_high_overlap,
    }
    outcomes: list[dict[str, Any]] = []

    for fixture, baseline in zip(fixtures, baseline_results):
        for name, fn in perturbations.items():
            if name == "remove_strongest_support":
                stressed_fixture = fn(fixture, baseline)
            elif name in {"add_contradiction", "duplicate_weak_evidence", "inject_noisy_high_overlap"}:
                stressed_fixture = fn(fixture, fixture["fixture_id"])
            elif name == "reduce_coverage":
                stressed_fixture = fn(fixture, baseline)
            else:
                stressed_fixture = fn(fixture)
            stressed = _evaluate_fixture(stressed_fixture)
            passed = _stress_expectation(name, baseline, stressed)
            outcomes.append(
                {
                    "fixture_id": fixture["fixture_id"],
                    "perturbation": name,
                    "passed": passed,
                    "baseline_confidence": float((baseline.get("selected") or {}).get("final_confidence", 0.0)),
                    "stressed_confidence": float((stressed.get("selected") or {}).get("final_confidence", 0.0)),
                    "baseline_verdict": ((baseline.get("selected") or {}).get("claim_ledger", [{}])[0]).get("verdict"),
                    "stressed_verdict": ((stressed.get("selected") or {}).get("claim_ledger", [{}])[0]).get("verdict"),
                    "baseline_contradiction": float(
                        (baseline.get("selected") or {}).get("adjudication", {}).get("source_weighted_contradiction", 0.0)
                    ),
                    "stressed_contradiction": float(
                        (stressed.get("selected") or {}).get("adjudication", {}).get("source_weighted_contradiction", 0.0)
                    ),
                }
            )

    failed = [row for row in outcomes if not row["passed"]]
    return {
        "schema_version": EPISTEMIC_EVAL_SCHEMA_VERSION,
        "total": len(outcomes),
        "failed": len(failed),
        "passed": len(failed) == 0,
        "outcomes": outcomes,
    }


def run_challenge_suite(fixtures: list[dict[str, Any]], *, suite_id: str | None = None) -> dict[str, Any]:
    suite_id = suite_id or f"epistemic-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
    results = [_evaluate_fixture(fixture) for fixture in fixtures]

    challenge_results = {
        "schema_version": EPISTEMIC_EVAL_SCHEMA_VERSION,
        "suite_id": suite_id,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "fixtures": results,
        "all_expected_checks_passed": all(all(row["expected_checks"].values()) for row in results),
    }
    calibration = _build_calibration_summary(results)
    calibration["suite_id"] = suite_id
    calibration["generated_at_utc"] = challenge_results["generated_at_utc"]

    stress = _run_stress_tests(fixtures, results)
    stress["suite_id"] = suite_id
    stress["generated_at_utc"] = challenge_results["generated_at_utc"]

    return {
        "suite_id": suite_id,
        "challenge_set_results": challenge_results,
        "calibration_summary": calibration,
        "stress_test_summary": stress,
    }


def compare_challenge_runs(left: dict[str, Any], right: dict[str, Any]) -> dict[str, Any]:
    left_cases = {
        row["fixture_id"]: row
        for row in left.get("challenge_set_results", {}).get("fixtures", [])
        if isinstance(row, dict) and row.get("fixture_id")
    }
    right_cases = {
        row["fixture_id"]: row
        for row in right.get("challenge_set_results", {}).get("fixtures", [])
        if isinstance(row, dict) and row.get("fixture_id")
    }
    shared = sorted(set(left_cases) & set(right_cases))

    verdict_flips = []
    confidence_drift = []
    challenge_regressions = []
    for fixture_id in shared:
        left_row = left_cases[fixture_id]
        right_row = right_cases[fixture_id]
        l_verdict = ((left_row.get("selected") or {}).get("claim_ledger", [{}])[0]).get("verdict")
        r_verdict = ((right_row.get("selected") or {}).get("claim_ledger", [{}])[0]).get("verdict")
        if l_verdict != r_verdict:
            verdict_flips.append({"fixture_id": fixture_id, "left": l_verdict, "right": r_verdict})

        l_conf = float((left_row.get("selected") or {}).get("final_confidence", 0.0))
        r_conf = float((right_row.get("selected") or {}).get("final_confidence", 0.0))
        if abs(l_conf - r_conf) >= 0.05:
            confidence_drift.append({"fixture_id": fixture_id, "left": l_conf, "right": r_conf, "delta": round(r_conf - l_conf, 4)})

        if all(left_row.get("expected_checks", {}).values()) and not all(right_row.get("expected_checks", {}).values()):
            challenge_regressions.append({"fixture_id": fixture_id, "left_pass": True, "right_pass": False})

    def _rate(payload: dict[str, Any], key: str) -> float:
        return float(payload.get("calibration_summary", {}).get(key, 0.0))

    return {
        "left_suite_id": left.get("suite_id"),
        "right_suite_id": right.get("suite_id"),
        "verdict_flips": verdict_flips,
        "confidence_drift": confidence_drift,
        "new_overconfidence_cases": max(0.0, _rate(right, "overconfidence_flag_rate") - _rate(left, "overconfidence_flag_rate")),
        "new_unresolved_or_unsupported_errors": max(
            0.0,
            _rate(right, "unsupported_high_confidence_rate") - _rate(left, "unsupported_high_confidence_rate"),
        ),
        "challenge_set_regressions": challenge_regressions,
    }
