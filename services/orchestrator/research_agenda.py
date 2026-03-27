from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
from typing import Any

from services.orchestrator.cross_run_memory import lexical_similarity

ACTION_SET = {
    "retrieve_more_support",
    "run_challenger_query",
    "resolve_low_coverage",
    "disambiguate_mechanism",
    "revisit_rejected_hypothesis",
    "rerun_with_prior_memory",
    "defer_insufficient_signal",
    "mark_persistently_unresolved",
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _agenda_item_id(*, run_id: str, item_type: str, hypothesis_id: str | None, claim_id: str | None, description: str) -> str:
    fingerprint = sha256(
        f"{run_id}:{item_type}:{hypothesis_id or ''}:{claim_id or ''}:{description.strip().lower()}".encode("utf-8")
    ).hexdigest()[:12]
    return f"agenda-{fingerprint}"


def _urgency_from_score(score: float) -> str:
    if score >= 0.85:
        return "high"
    if score >= 0.6:
        return "medium"
    return "low"


def _priority_components(
    *,
    item_type: str,
    verdict: str | None,
    contradiction_severity: str | None,
    coverage_score: float | None,
    recurrence_count: int,
    affects_selected_hypothesis: bool,
    adaptive_stalled: bool,
    carryover: bool,
) -> dict[str, float]:
    verdict_weight = {
        "unresolved": 0.35,
        "mixed": 0.28,
        "unsupported": 0.23,
    }.get((verdict or "").lower(), 0.1)
    contradiction_weight = {
        "major": 0.2,
        "moderate": 0.13,
        "minor": 0.07,
        "none": 0.0,
    }.get((contradiction_severity or "none").lower(), 0.0)
    low_coverage = 0.18 if (coverage_score is not None and coverage_score < 0.4) else 0.0
    recurrence_weight = min(0.2, max(0, recurrence_count - 1) * 0.08)
    selected_weight = 0.12 if affects_selected_hypothesis else 0.0
    stalled_weight = 0.08 if adaptive_stalled else 0.0
    carryover_weight = 0.1 if carryover else 0.0
    type_weight = {
        "persistent_contradiction_case": 0.16,
        "persistent_open_problem": 0.16,
        "repeated_low_coverage_gap": 0.14,
        "carryover_unresolved": 0.12,
        "revisit_rejected_hypothesis": 0.09,
    }.get(item_type, 0.04)

    raw = (
        verdict_weight
        + contradiction_weight
        + low_coverage
        + recurrence_weight
        + selected_weight
        + stalled_weight
        + carryover_weight
        + type_weight
    )
    final_score = round(min(0.99, raw), 4)
    return {
        "verdict_weight": round(verdict_weight, 4),
        "contradiction_weight": round(contradiction_weight, 4),
        "low_coverage_weight": round(low_coverage, 4),
        "recurrence_weight": round(recurrence_weight, 4),
        "selected_hypothesis_weight": round(selected_weight, 4),
        "adaptive_stalled_weight": round(stalled_weight, 4),
        "carryover_weight": round(carryover_weight, 4),
        "item_type_weight": round(type_weight, 4),
        "final_score": final_score,
    }


def _action_for_item(*, item_type: str, verdict: str | None, coverage_score: float | None, recurrence_count: int) -> str:
    if item_type in {"persistent_open_problem", "repeated_contradiction_case"} and recurrence_count >= 3:
        return "mark_persistently_unresolved"
    if item_type == "revisit_rejected_hypothesis":
        return "revisit_rejected_hypothesis"
    if item_type == "repeated_low_coverage_gap" or (coverage_score is not None and coverage_score < 0.4):
        return "resolve_low_coverage"
    if verdict == "mixed":
        return "disambiguate_mechanism"
    if verdict == "unsupported":
        return "run_challenger_query"
    if verdict == "unresolved":
        return "retrieve_more_support"
    return "defer_insufficient_signal"


def _dedupe_key(item: dict[str, Any]) -> tuple[str | None, str | None, str]:
    return (
        item.get("hypothesis_id"),
        item.get("claim_id"),
        str(item.get("item_type", "")),
    )


def build_research_program_artifacts(
    *,
    run_id: str,
    selected_hypothesis_id: str | None,
    selected_claim_ledger: list[dict[str, Any]],
    evidence_gap_records: list[dict[str, Any]],
    carryover_unresolved_items: list[dict[str, Any]],
    reused_prior_run_items: dict[str, Any],
    prior_run_memory_snapshots: list[dict[str, Any]],
    adaptive_reasoning_summary: dict[str, Any],
    hypothesis_ranking: list[dict[str, Any]],
    top_k: int = 5,
) -> dict[str, dict[str, Any]]:
    adaptive_stalled = any(
        rule in set(adaptive_reasoning_summary.get("stop_rules_fired", []))
        for rule in (
            "no_meaningful_new_evidence_added",
            "no_meaningful_claim_verdict_changes",
            "no_meaningful_coverage_improvement",
        )
    )
    source_run_ids = sorted({run_id, *(reused_prior_run_items.get("source_run_ids", []))})

    prior_unresolved_texts = [
        str(row.get("claim_text", ""))
        for snap in prior_run_memory_snapshots
        for row in snap.get("unresolved_claims", [])
        if row.get("claim_text")
    ]
    prior_gap_types = [
        str(row.get("gap_type", ""))
        for snap in prior_run_memory_snapshots
        for row in snap.get("evidence_gaps", [])
        if row.get("gap_type")
    ]
    low_coverage_recurrence = Counter(prior_gap_types)["low_coverage"]

    raw_items: list[dict[str, Any]] = []

    for claim in selected_claim_ledger:
        verdict = str(claim.get("verdict", "")).lower()
        contradiction = str(claim.get("contradiction_severity", "none"))
        coverage = float(claim.get("coverage_score", 0.0))
        claim_text = str(claim.get("claim_text", ""))
        if verdict not in {"unresolved", "mixed", "unsupported"}:
            continue
        recurrence = 1 + sum(1 for text in prior_unresolved_texts if lexical_similarity(claim_text, text) >= 0.65)
        item_type = "unresolved_claim"
        if recurrence >= 3 and verdict == "unresolved":
            item_type = "persistent_open_problem"
        elif recurrence >= 2 and contradiction in {"major", "moderate"}:
            item_type = "repeated_contradiction_case"
        elif recurrence >= 2 and coverage < 0.4:
            item_type = "repeated_low_coverage_gap"

        raw_items.append(
            {
                "source_run_ids": source_run_ids,
                "hypothesis_id": claim.get("hypothesis_id"),
                "claim_id": claim.get("claim_id"),
                "item_type": item_type,
                "description": f"Claim needs additional adjudication: {claim_text}",
                "current_status": verdict,
                "recurrence_count": recurrence,
                "coverage_score": coverage,
                "contradiction_severity": contradiction,
                "verdict": verdict,
                "carryover": False,
                "recommended_query": f"Independent evidence for claim: {claim_text}",
                "recommended_challenger_query": f"Contrary evidence for claim: {claim_text}",
                "defer_reason": None,
            }
        )

    for gap in evidence_gap_records:
        gap_type = str(gap.get("gap_type", ""))
        recurrence = 1 + (low_coverage_recurrence if gap_type == "low_coverage" else 0)
        item_type = "evidence_gap"
        if gap_type == "low_coverage" and recurrence >= 2:
            item_type = "repeated_low_coverage_gap"
        raw_items.append(
            {
                "source_run_ids": source_run_ids,
                "hypothesis_id": gap.get("hypothesis_id"),
                "claim_id": gap.get("claim_id"),
                "item_type": item_type,
                "description": str(gap.get("description") or f"Evidence gap: {gap_type}"),
                "current_status": "open_gap",
                "recurrence_count": recurrence,
                "coverage_score": 0.2 if gap_type == "low_coverage" else None,
                "contradiction_severity": "major" if gap_type == "major_contradiction_low_support" else "none",
                "verdict": None,
                "carryover": False,
                "recommended_query": gap.get("suggested_followup_query"),
                "recommended_challenger_query": gap.get("suggested_challenger_query"),
                "defer_reason": None,
            }
        )

    for row in carryover_unresolved_items:
        status = row.get("carryover_status")
        if status not in {"remained_unresolved", "partially_improved", "pending_resolution"}:
            continue
        raw_items.append(
            {
                "source_run_ids": sorted({run_id, str(row.get("source_run_id", ""))}),
                "hypothesis_id": None,
                "claim_id": row.get("mapped_current_claim_id") or row.get("prior_claim_id"),
                "item_type": "carryover_unresolved",
                "description": str(row.get("prior_claim_text") or "Carryover unresolved claim"),
                "current_status": status,
                "recurrence_count": 2,
                "coverage_score": None,
                "contradiction_severity": "none",
                "verdict": row.get("mapped_current_verdict") or row.get("prior_verdict"),
                "carryover": True,
                "recommended_query": None,
                "recommended_challenger_query": None,
                "defer_reason": None,
                "lineage": row.get("lineage", {}),
            }
        )

    for row in reused_prior_run_items.get("seed_hypotheses", []):
        if row.get("reuse_type") != "previously_rejected":
            continue
        raw_items.append(
            {
                "source_run_ids": sorted({run_id, str(row.get("source_run_id", ""))}),
                "hypothesis_id": row.get("hypothesis_id"),
                "claim_id": None,
                "item_type": "revisit_rejected_hypothesis",
                "description": f"Bounded revisit candidate: {row.get('statement')}",
                "current_status": "candidate_revisit",
                "recurrence_count": 1,
                "coverage_score": None,
                "contradiction_severity": "none",
                "verdict": None,
                "carryover": True,
                "recommended_query": f"Independent evidence for alternative hypothesis: {row.get('statement')}",
                "recommended_challenger_query": f"Failure cases for alternative hypothesis: {row.get('statement')}",
                "defer_reason": None,
            }
        )

    deduped: dict[tuple[str | None, str | None, str], dict[str, Any]] = {}
    for row in raw_items:
        key = _dedupe_key(row)
        if key not in deduped or row.get("recurrence_count", 0) > deduped[key].get("recurrence_count", 0):
            deduped[key] = row

    agenda_items: list[dict[str, Any]] = []
    priority_scores: list[dict[str, Any]] = []
    for row in deduped.values():
        components = _priority_components(
            item_type=str(row.get("item_type", "")),
            verdict=str(row.get("verdict", "")).lower() if row.get("verdict") else None,
            contradiction_severity=row.get("contradiction_severity"),
            coverage_score=row.get("coverage_score"),
            recurrence_count=int(row.get("recurrence_count", 1)),
            affects_selected_hypothesis=row.get("hypothesis_id") == selected_hypothesis_id,
            adaptive_stalled=adaptive_stalled,
            carryover=bool(row.get("carryover", False)),
        )
        action = _action_for_item(
            item_type=str(row.get("item_type", "")),
            verdict=str(row.get("verdict", "")).lower() if row.get("verdict") else None,
            coverage_score=row.get("coverage_score"),
            recurrence_count=int(row.get("recurrence_count", 1)),
        )
        agenda_item_id = _agenda_item_id(
            run_id=run_id,
            item_type=str(row.get("item_type", "")),
            hypothesis_id=row.get("hypothesis_id"),
            claim_id=row.get("claim_id"),
            description=str(row.get("description", "")),
        )
        item = {
            "agenda_item_id": agenda_item_id,
            "source_run_ids": row.get("source_run_ids", source_run_ids),
            "hypothesis_id": row.get("hypothesis_id"),
            "claim_id": row.get("claim_id"),
            "item_type": row.get("item_type"),
            "description": row.get("description"),
            "current_status": row.get("current_status"),
            "priority_score": components["final_score"],
            "urgency": _urgency_from_score(components["final_score"]),
            "recurrence_count": row.get("recurrence_count", 1),
            "recommended_next_action": action,
            "recommended_query": row.get("recommended_query"),
            "recommended_challenger_query": row.get("recommended_challenger_query"),
            "rationale": f"Prioritized via explicit score components; adaptive_stalled={adaptive_stalled}",
            "defer_reason": row.get("defer_reason"),
        }
        if row.get("lineage"):
            item["lineage"] = row["lineage"]
        agenda_items.append(item)
        priority_scores.append(
            {
                "agenda_item_id": agenda_item_id,
                "run_id": run_id,
                "item_type": row.get("item_type"),
                "score_components": components,
            }
        )

    agenda_items = sorted(agenda_items, key=lambda item: (-float(item["priority_score"]), str(item["agenda_item_id"])))
    priority_scores = sorted(priority_scores, key=lambda item: item["agenda_item_id"])

    persistent_carryover_items = [
        {
            "agenda_item_id": item["agenda_item_id"],
            "category": item["item_type"],
            "source_run_ids": item["source_run_ids"],
            "claim_id": item.get("claim_id"),
            "hypothesis_id": item.get("hypothesis_id"),
            "recurrence_count": item.get("recurrence_count", 1),
            "lineage": item.get("lineage", {}),
        }
        for item in agenda_items
        if item.get("item_type") in {"persistent_open_problem", "repeated_low_coverage_gap", "repeated_contradiction_case"}
    ]

    top_queue = [
        {
            "position": idx,
            "agenda_item_id": item["agenda_item_id"],
            "priority_score": item["priority_score"],
            "recommended_next_action": item["recommended_next_action"],
            "claim_id": item.get("claim_id"),
            "hypothesis_id": item.get("hypothesis_id"),
        }
        for idx, item in enumerate(agenda_items[: max(1, top_k)], start=1)
    ]

    deferred_count = len([row for row in agenda_items if row.get("recommended_next_action") == "defer_insufficient_signal"])
    unresolved_count = len([row for row in agenda_items if row.get("current_status") in {"unresolved", "remained_unresolved"}])

    program_summary = {
        "run_id": run_id,
        "artifact_schema_version": None,
        "generated_at_utc": _now_iso(),
        "what_remains_unresolved": unresolved_count,
        "what_matters_most_next": [row["agenda_item_id"] for row in agenda_items[: max(1, top_k)]],
        "likely_receive_another_run": [
            row["agenda_item_id"]
            for row in agenda_items
            if row["recommended_next_action"] in {"retrieve_more_support", "resolve_low_coverage", "rerun_with_prior_memory"}
        ][: max(1, top_k)],
        "should_be_deferred": [
            row["agenda_item_id"] for row in agenda_items if row["recommended_next_action"] == "defer_insufficient_signal"
        ],
        "unresolved_across_multiple_runs": [
            row["agenda_item_id"] for row in agenda_items if int(row.get("recurrence_count", 1)) >= 2
        ],
        "action_queue": top_queue,
        "persistent_unresolved_count": len(persistent_carryover_items),
        "deferred_count": deferred_count,
        "selected_hypothesis_id": selected_hypothesis_id,
        "hypothesis_ranking_snapshot": [
            {
                "rank": row.get("rank"),
                "hypothesis_id": row.get("hypothesis_id"),
                "selected": row.get("selected", False),
            }
            for row in hypothesis_ranking
        ],
    }

    return {
        "research_agenda": {
            "run_id": run_id,
            "artifact_schema_version": None,
            "generated_at_utc": _now_iso(),
            "source_run_ids": source_run_ids,
            "agenda_item_ids": [row["agenda_item_id"] for row in agenda_items],
            "item_count": len(agenda_items),
            "top_priority_action_queue": [row["agenda_item_id"] for row in top_queue],
        },
        "agenda_items": {
            "run_id": run_id,
            "artifact_schema_version": None,
            "generated_at_utc": _now_iso(),
            "items": agenda_items,
        },
        "agenda_priority_scores": {
            "run_id": run_id,
            "artifact_schema_version": None,
            "generated_at_utc": _now_iso(),
            "scores": priority_scores,
            "formula_version": "v1-transparent-bounded",
        },
        "program_summary": program_summary,
        "persistent_carryover_items": {
            "run_id": run_id,
            "artifact_schema_version": None,
            "generated_at_utc": _now_iso(),
            "items": persistent_carryover_items,
        },
        "top_priority_action_queue": {
            "run_id": run_id,
            "artifact_schema_version": None,
            "generated_at_utc": _now_iso(),
            "queue": top_queue,
            "action_set": sorted(ACTION_SET),
        },
    }
