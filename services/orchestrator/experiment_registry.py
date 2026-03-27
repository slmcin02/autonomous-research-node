from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
from typing import Any

CLAIM_STATUS_LADDER = [
    "tentative",
    "weakly_supported",
    "supported",
    "strongly_supported",
    "mixed",
    "unresolved",
    "weakened",
    "unsupported",
]
STATUS_INDEX = {status: idx for idx, status in enumerate(CLAIM_STATUS_LADDER)}
EXPERIMENT_TYPES = {
    "claim_verification_test",
    "claim_falsification_test",
    "contradiction_resolution_test",
    "low_coverage_resolution_test",
    "mechanism_disambiguation_test",
    "rejected_hypothesis_revisit_test",
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _stable_experiment_id(
    *,
    run_id: str,
    claim_id: str | None,
    hypothesis_id: str | None,
    experiment_type: str,
    title: str,
) -> str:
    digest = sha256(
        f"{run_id}:{claim_id or ''}:{hypothesis_id or ''}:{experiment_type}:{title.strip().lower()}".encode("utf-8")
    ).hexdigest()[:12]
    return f"exp-{digest}"


def _resolve_status_from_claim(claim: dict[str, Any]) -> str:
    verdict = str(claim.get("verdict", "")).lower()
    coverage = float(claim.get("coverage_score", 0.0) or 0.0)
    contradiction = str(claim.get("contradiction_severity", "none")).lower()
    balance = float(claim.get("evidence_balance", 0.0) or 0.0)

    if verdict == "supported":
        if coverage >= 0.75 and contradiction in {"none", "minor"}:
            return "strongly_supported"
        if coverage >= 0.45:
            return "supported"
        return "weakly_supported"
    if verdict == "mixed":
        return "mixed"
    if verdict == "unsupported":
        return "unsupported"
    if verdict == "unresolved":
        if contradiction in {"major", "moderate"} and balance < -0.15:
            return "weakened"
        if coverage < 0.35:
            return "tentative"
        return "unresolved"
    return "tentative"


def _priority_score(
    *,
    current_status: str,
    contradiction_severity: str,
    coverage_score: float,
    recurrence_count: int,
    benchmark_failed: bool,
    carryover_unresolved: bool,
) -> float:
    status_weight = {
        "unsupported": 0.92,
        "weakened": 0.9,
        "mixed": 0.82,
        "unresolved": 0.8,
        "tentative": 0.72,
        "weakly_supported": 0.6,
        "supported": 0.35,
        "strongly_supported": 0.2,
    }.get(current_status, 0.5)
    contradiction_weight = {
        "major": 0.14,
        "moderate": 0.1,
        "minor": 0.04,
        "none": 0.0,
    }.get(contradiction_severity, 0.0)
    low_coverage_weight = 0.12 if coverage_score < 0.4 else 0.0
    recurrence_weight = min(0.18, max(0, recurrence_count - 1) * 0.07)
    benchmark_weight = 0.1 if benchmark_failed else 0.0
    carryover_weight = 0.08 if carryover_unresolved else 0.0
    return round(
        min(
            0.99,
            status_weight + contradiction_weight + low_coverage_weight + recurrence_weight + benchmark_weight + carryover_weight,
        ),
        4,
    )


def _method_for_type(experiment_type: str) -> str:
    return {
        "claim_verification_test": "targeted_followup_retrieval",
        "claim_falsification_test": "challenger_retrieval",
        "contradiction_resolution_test": "side_by_side_source_adjudication",
        "low_coverage_resolution_test": "coverage_expansion_retrieval",
        "mechanism_disambiguation_test": "mechanism_competing_hypothesis_check",
        "rejected_hypothesis_revisit_test": "bounded_prior_hypothesis_revisit",
    }.get(experiment_type, "targeted_followup_retrieval")


def _target_status(current_status: str, experiment_type: str) -> str:
    if experiment_type in {"claim_falsification_test", "contradiction_resolution_test"} and current_status in {
        "supported",
        "strongly_supported",
        "weakly_supported",
        "tentative",
    }:
        return "weakened"
    if current_status in {"unsupported", "weakened", "mixed", "unresolved", "tentative"}:
        return "supported"
    if current_status == "weakly_supported":
        return "supported"
    if current_status == "supported":
        return "strongly_supported"
    return current_status


def _build_protocol(
    *,
    claim: dict[str, Any],
    current_status: str,
    target_status: str,
    recurrence_count: int,
    benchmark_failed: bool,
    carryover_unresolved: bool,
) -> dict[str, Any]:
    contradiction = str(claim.get("contradiction_severity", "none")).lower()
    coverage = float(claim.get("coverage_score", 0.0) or 0.0)
    evidence_balance = float(claim.get("evidence_balance", 0.0) or 0.0)

    upgrade_conditions = [
        {
            "condition_id": "verdict_improves",
            "evidence_signal": "readjudication_deltas",
            "threshold": "claim verdict moves from unresolved/mixed/unsupported to supported",
        },
        {
            "condition_id": "coverage_improves",
            "evidence_signal": "coverage_score",
            "threshold": "coverage_score >= 0.6",
        },
        {
            "condition_id": "contradiction_reduced",
            "evidence_signal": "contradiction_severity",
            "threshold": "contradiction_severity in {none, minor}",
        },
    ]
    downgrade_conditions = [
        {
            "condition_id": "contradiction_persists",
            "evidence_signal": "contradiction_severity",
            "threshold": "contradiction_severity in {major, moderate}",
        },
        {
            "condition_id": "unresolved_persistence",
            "evidence_signal": "carryover_unresolved_items",
            "threshold": "claim remains unresolved for >=2 runs",
        },
        {
            "condition_id": "benchmark_or_gate_failure",
            "evidence_signal": "acceptance_gate_results",
            "threshold": "benchmark/gate reports unresolved-risk or contradiction-risk",
        },
    ]

    return {
        "current_claim_status": current_status,
        "target_claim_status": target_status,
        "status_ladder": CLAIM_STATUS_LADDER,
        "current_status_index": STATUS_INDEX.get(current_status),
        "target_status_index": STATUS_INDEX.get(target_status),
        "upgrade_conditions": upgrade_conditions,
        "downgrade_conditions": downgrade_conditions,
        "evidence_snapshot": {
            "verdict": claim.get("verdict"),
            "coverage_score": coverage,
            "contradiction_severity": contradiction,
            "evidence_balance": evidence_balance,
            "recurrence_count": recurrence_count,
            "benchmark_failed": benchmark_failed,
            "carryover_unresolved": carryover_unresolved,
        },
    }


def build_experiment_artifacts(
    *,
    run_id: str,
    selected_claim_ledger: list[dict[str, Any]],
    evidence_gap_records: list[dict[str, Any]],
    carryover_unresolved_items: list[dict[str, Any]],
    reused_prior_run_items: dict[str, Any],
    prior_run_memory_snapshots: list[dict[str, Any]],
    agenda_items: list[dict[str, Any]],
    benchmark_results: dict[str, Any],
    acceptance_gate_results: dict[str, Any],
    top_k: int = 5,
) -> dict[str, dict[str, Any]]:
    source_run_ids = sorted({run_id, *(reused_prior_run_items.get("source_run_ids", []))})

    prior_claim_texts = [
        str(row.get("claim_text", ""))
        for snap in prior_run_memory_snapshots
        for row in snap.get("unresolved_claims", [])
        if isinstance(row, dict)
    ]
    recurrence_by_claim_id = Counter(
        str(row.get("mapped_current_claim_id") or row.get("prior_claim_id"))
        for row in carryover_unresolved_items
        if row.get("carryover_status") in {"remained_unresolved", "pending_resolution", "partially_improved"}
    )
    failed_gate_ids = set(acceptance_gate_results.get("failed_gate_ids", []))
    benchmark_failed = bool(benchmark_results) and (
        benchmark_results.get("pass_rate", 1.0) < 0.75 or bool(failed_gate_ids)
    )

    claim_status_protocol: list[dict[str, Any]] = []
    experiment_items: list[dict[str, Any]] = []

    for claim in selected_claim_ledger:
        claim_id = claim.get("claim_id")
        claim_text = str(claim.get("claim_text", "")).strip()
        if not claim_id or not claim_text:
            continue
        current_status = _resolve_status_from_claim(claim)
        contradiction = str(claim.get("contradiction_severity", "none")).lower()
        coverage = float(claim.get("coverage_score", 0.0) or 0.0)
        verdict = str(claim.get("verdict", "")).lower()
        recurrence = 1 + recurrence_by_claim_id.get(str(claim_id), 0)
        recurrence += sum(1 for text in prior_claim_texts if text and text.lower() == claim_text.lower())
        carryover_unresolved = recurrence > 1

        if verdict in {"unsupported"}:
            experiment_type = "claim_verification_test"
        elif contradiction in {"major", "moderate"}:
            experiment_type = "contradiction_resolution_test"
        elif coverage < 0.4:
            experiment_type = "low_coverage_resolution_test"
        elif verdict == "mixed":
            experiment_type = "mechanism_disambiguation_test"
        elif verdict in {"unresolved"}:
            experiment_type = "claim_verification_test"
        else:
            experiment_type = "claim_falsification_test"

        target_status = _target_status(current_status, experiment_type)
        priority = _priority_score(
            current_status=current_status,
            contradiction_severity=contradiction,
            coverage_score=coverage,
            recurrence_count=recurrence,
            benchmark_failed=benchmark_failed,
            carryover_unresolved=carryover_unresolved,
        )
        protocol = _build_protocol(
            claim=claim,
            current_status=current_status,
            target_status=target_status,
            recurrence_count=recurrence,
            benchmark_failed=benchmark_failed,
            carryover_unresolved=carryover_unresolved,
        )
        experiment_id = _stable_experiment_id(
            run_id=run_id,
            claim_id=str(claim_id),
            hypothesis_id=str(claim.get("hypothesis_id") or ""),
            experiment_type=experiment_type,
            title=f"{experiment_type}::{claim_text[:60]}",
        )
        item = {
            "experiment_id": experiment_id,
            "source_run_ids": source_run_ids,
            "hypothesis_id": claim.get("hypothesis_id"),
            "claim_id": claim_id,
            "experiment_type": experiment_type,
            "title": f"{experiment_type.replace('_', ' ').title()} for claim {claim_id}",
            "description": f"Bounded experiment for claim adjudication: {claim_text}",
            "current_status": "ready",
            "target_claim_status": target_status,
            "priority_score": priority,
            "recommended_method": _method_for_type(experiment_type),
            "recommended_query": f"Independent evidence test for claim: {claim_text}",
            "recommended_challenger_query": f"Counter-evidence test for claim: {claim_text}",
            "success_criteria": [
                "readjudication_deltas shows favorable verdict movement",
                "coverage_score increases by at least 0.2",
            ],
            "failure_criteria": [
                "contradiction severity remains moderate/major",
                "claim remains unresolved across additional runs",
            ],
            "rationale": f"Current status={current_status}, verdict={verdict}, contradiction={contradiction}, coverage={coverage}",
            "upgrade_downgrade_rules": protocol,
            "lineage": {
                "originating_runs": source_run_ids,
                "prior_unresolved_items": [
                    row
                    for row in carryover_unresolved_items
                    if (row.get("mapped_current_claim_id") or row.get("prior_claim_id")) == claim_id
                ],
                "prior_agenda_items": [
                    row for row in agenda_items if row.get("claim_id") == claim_id
                ],
                "prior_benchmark_failures": sorted(failed_gate_ids),
                "prior_carryover_unresolved_items": [
                    row
                    for row in carryover_unresolved_items
                    if row.get("carryover_status") in {"remained_unresolved", "pending_resolution", "partially_improved"}
                    and (row.get("mapped_current_claim_id") or row.get("prior_claim_id")) == claim_id
                ],
            },
        }
        experiment_items.append(item)
        claim_status_protocol.append(
            {
                "claim_id": claim_id,
                "hypothesis_id": claim.get("hypothesis_id"),
                "claim_text": claim_text,
                "protocol": protocol,
                "linked_experiment_ids": [experiment_id],
            }
        )

    for row in reused_prior_run_items.get("seed_hypotheses", []):
        if row.get("reuse_type") != "previously_rejected":
            continue
        statement = str(row.get("statement", "")).strip()
        if not statement:
            continue
        exp_id = _stable_experiment_id(
            run_id=run_id,
            claim_id=None,
            hypothesis_id=str(row.get("hypothesis_id") or ""),
            experiment_type="rejected_hypothesis_revisit_test",
            title=statement,
        )
        experiment_items.append(
            {
                "experiment_id": exp_id,
                "source_run_ids": sorted({run_id, str(row.get("source_run_id", ""))}),
                "hypothesis_id": row.get("hypothesis_id"),
                "claim_id": None,
                "experiment_type": "rejected_hypothesis_revisit_test",
                "title": f"Revisit rejected hypothesis {row.get('hypothesis_id')}",
                "description": f"Bounded revisit of rejected hypothesis: {statement}",
                "current_status": "candidate",
                "target_claim_status": "tentative",
                "priority_score": 0.45,
                "recommended_method": _method_for_type("rejected_hypothesis_revisit_test"),
                "recommended_query": f"Evidence for rejected hypothesis: {statement}",
                "recommended_challenger_query": f"Failure case search for rejected hypothesis: {statement}",
                "success_criteria": ["At least one claim shifts from unsupported to tentative or weakly_supported"],
                "failure_criteria": ["No evidence gain after bounded retrieval"],
                "rationale": "Cross-run rejected hypothesis revisit remains bounded and explicit.",
                "upgrade_downgrade_rules": {
                    "current_claim_status": "unsupported",
                    "target_claim_status": "tentative",
                    "status_ladder": CLAIM_STATUS_LADDER,
                    "upgrade_conditions": [
                        {
                            "condition_id": "new_support_evidence",
                            "evidence_signal": "followup_retrieval_results",
                            "threshold": "new supporting evidence_refs are non-empty",
                        }
                    ],
                    "downgrade_conditions": [
                        {
                            "condition_id": "repeat_failure",
                            "evidence_signal": "carryover_unresolved_items",
                            "threshold": "revisit fails in >=2 consecutive runs",
                        }
                    ],
                },
                "lineage": {
                    "originating_runs": sorted({run_id, str(row.get("source_run_id", ""))}),
                    "prior_unresolved_items": [],
                    "prior_agenda_items": [a for a in agenda_items if a.get("item_type") == "revisit_rejected_hypothesis"],
                    "prior_benchmark_failures": sorted(failed_gate_ids),
                    "prior_carryover_unresolved_items": [],
                },
            }
        )

    experiment_items.sort(key=lambda row: float(row.get("priority_score", 0.0)), reverse=True)
    queue = experiment_items[: max(1, top_k)]

    upgradeable_claims = [
        {
            "claim_id": row.get("claim_id"),
            "hypothesis_id": row.get("hypothesis_id"),
            "experiment_id": row.get("experiment_id"),
            "priority_score": row.get("priority_score"),
            "target_claim_status": row.get("target_claim_status"),
        }
        for row in experiment_items
        if row.get("claim_id") and row.get("target_claim_status") in {"supported", "strongly_supported"}
    ][:10]
    downgrade_risk_claims = [
        {
            "claim_id": row.get("claim_id"),
            "hypothesis_id": row.get("hypothesis_id"),
            "experiment_id": row.get("experiment_id"),
            "priority_score": row.get("priority_score"),
            "risk_reason": row.get("rationale"),
        }
        for row in experiment_items
        if row.get("claim_id") and row.get("target_claim_status") in {"weakened", "unsupported"}
    ][:10]
    persistent_unresolved = [
        {
            "claim_id": row.get("claim_id"),
            "experiment_id": row.get("experiment_id"),
            "priority_score": row.get("priority_score"),
            "lineage_count": len(row.get("lineage", {}).get("prior_carryover_unresolved_items", [])),
        }
        for row in experiment_items
        if row.get("claim_id")
        and len(row.get("lineage", {}).get("prior_carryover_unresolved_items", [])) >= 1
    ][:10]
    deferred = [
        {
            "experiment_id": row.get("experiment_id"),
            "claim_id": row.get("claim_id"),
            "priority_score": row.get("priority_score"),
            "defer_reason": "below_top_queue_threshold",
        }
        for row in experiment_items[top_k: top_k + 10]
    ]

    return {
        "experiment_registry": {
            "run_id": run_id,
            "generated_at_utc": _now_iso(),
            "source_run_ids": source_run_ids,
            "status_ladder": CLAIM_STATUS_LADDER,
            "item_count": len(experiment_items),
            "experiment_ids": [row.get("experiment_id") for row in experiment_items],
            "top_experiment_queue_ids": [row.get("experiment_id") for row in queue],
        },
        "experiment_items": {
            "run_id": run_id,
            "generated_at_utc": _now_iso(),
            "status_ladder": CLAIM_STATUS_LADDER,
            "items": experiment_items,
        },
        "claim_status_protocol": {
            "run_id": run_id,
            "generated_at_utc": _now_iso(),
            "status_ladder": CLAIM_STATUS_LADDER,
            "claims": claim_status_protocol,
        },
        "upgrade_downgrade_rules": {
            "run_id": run_id,
            "generated_at_utc": _now_iso(),
            "status_ladder": CLAIM_STATUS_LADDER,
            "rules": [
                {
                    "experiment_id": row.get("experiment_id"),
                    "claim_id": row.get("claim_id"),
                    "hypothesis_id": row.get("hypothesis_id"),
                    "rules": row.get("upgrade_downgrade_rules", {}),
                }
                for row in experiment_items
            ],
        },
        "experiment_queue": {
            "run_id": run_id,
            "generated_at_utc": _now_iso(),
            "status_ladder": CLAIM_STATUS_LADDER,
            "queue": queue,
            "queue_size": len(queue),
        },
        "experiment_program_summary": {
            "run_id": run_id,
            "generated_at_utc": _now_iso(),
            "status_ladder": CLAIM_STATUS_LADDER,
            "top_experiments_next": queue,
            "most_upgradeable_claims": upgradeable_claims,
            "most_downgrade_risk_claims": downgrade_risk_claims,
            "persistent_unresolved_claim_lines": persistent_unresolved,
            "deferred_experiments": deferred,
        },
    }
