from __future__ import annotations

from typing import Any

from services.orchestrator.adaptive_reasoning import (
    apply_adaptive_readjudication,
    assess_evidence_novelty,
    build_adaptive_summary,
    build_round_delta,
    detect_evidence_gaps,
    evaluate_stop_criteria,
    snapshot_reasoning_state,
)
from services.orchestrator.state import EvidencePacket, RunState
from services.retrieval.rerank import rerank

MAX_FOLLOWUP_QUERIES = 3
MAX_CHALLENGER_QUERIES = 3
MAX_ADAPTIVE_ROUNDS_FALLBACK = 3
MAX_ADAPTIVE_ROUNDS_REAL = 2


def run(state: RunState, retrieval_client, tracer=None) -> RunState:
    max_rounds = (
        MAX_ADAPTIVE_ROUNDS_FALLBACK
        if str(getattr(retrieval_client, "mode", "fallback")).lower() == "fallback"
        else MAX_ADAPTIVE_ROUNDS_REAL
    )
    retrieval_budget_total = max_rounds * (MAX_FOLLOWUP_QUERIES + MAX_CHALLENGER_QUERIES)
    retrieval_budget_remaining = retrieval_budget_total
    all_gaps: list[dict[str, Any]] = []
    followup_results_all: list[dict[str, Any]] = []
    challenger_results_all: list[dict[str, Any]] = []
    readjudication_deltas_all: list[dict[str, Any]] = []
    round_summaries: list[dict[str, Any]] = []
    stop_rules_fired: list[str] = []

    evidence_items = list(state.evidence_package.get("evidence", []))
    evidence_by_id = {item.get("evidence_id"): item for item in evidence_items if item.get("evidence_id")}
    seen_novelty: dict[str, str] = {}

    for round_index in range(1, max_rounds + 1):
        gaps = detect_evidence_gaps(state.hypotheses)
        round_gaps = [{**row, "round_index": round_index} for row in gaps]
        all_gaps.extend(round_gaps)
        if not gaps:
            stop_rules_fired = ["no_meaningful_new_evidence_added", "round_converged_without_gaps"]
            break

        followup_limit = min(MAX_FOLLOWUP_QUERIES, retrieval_budget_remaining)
        challenger_limit = min(MAX_CHALLENGER_QUERIES, max(0, retrieval_budget_remaining - followup_limit))
        followup_gaps = gaps[:followup_limit]
        challenger_gaps = gaps[:challenger_limit]
        claim_to_new_evidence: dict[str, list[str]] = {}

        before_snapshot = snapshot_reasoning_state(state.hypotheses)
        followup_results, followup_ingestions = _run_targeted_stage(
            round_index=round_index,
            stage="followup",
            run_id=state.run_id,
            project_id=state.project_id,
            retrieval_client=retrieval_client,
            gaps=followup_gaps,
            evidence_items=evidence_items,
            evidence_by_id=evidence_by_id,
            claim_to_new_evidence=claim_to_new_evidence,
            seen_novelty=seen_novelty,
        )
        challenger_results, challenger_ingestions = _run_targeted_stage(
            round_index=round_index,
            stage="challenger",
            run_id=state.run_id,
            project_id=state.project_id,
            retrieval_client=retrieval_client,
            gaps=challenger_gaps,
            evidence_items=evidence_items,
            evidence_by_id=evidence_by_id,
            claim_to_new_evidence=claim_to_new_evidence,
            seen_novelty=seen_novelty,
        )
        round_queries_run = len(followup_results) + len(challenger_results)
        retrieval_budget_remaining = max(0, retrieval_budget_remaining - round_queries_run)

        _update_per_hypothesis_refs(state=state, evidence_by_id=evidence_by_id)
        _, readjudication_deltas = apply_adaptive_readjudication(
            hypotheses=state.hypotheses,
            evidence_items=evidence_items,
            claim_to_new_evidence=claim_to_new_evidence,
        )
        for row in readjudication_deltas:
            row["round_index"] = round_index
        after_snapshot = snapshot_reasoning_state(state.hypotheses)

        novelty_breakdown = _build_novelty_breakdown(followup_ingestions + challenger_ingestions)
        round_delta = build_round_delta(
            before_snapshot=before_snapshot,
            after_snapshot=after_snapshot,
            readjudication_deltas=readjudication_deltas,
            new_evidence_count=sum(1 for row in (followup_ingestions + challenger_ingestions) if row.get("added_new_item")),
            novel_evidence_count=novelty_breakdown.get("truly_new_evidence", 0),
            novelty_breakdown=novelty_breakdown,
            gaps_detected=len(gaps),
            followup_queries_run=len(followup_results),
            challenger_queries_run=len(challenger_results),
        )
        stop_decision = evaluate_stop_criteria(
            round_index=round_index,
            max_rounds=max_rounds,
            retrieval_budget_remaining=retrieval_budget_remaining,
            round_delta=round_delta,
        )
        round_summaries.append({"round_index": round_index, **round_delta, "stop_rules_fired": stop_decision["stop_rules_fired"]})
        followup_results_all.extend(followup_results)
        challenger_results_all.extend(challenger_results)
        readjudication_deltas_all.extend(readjudication_deltas)

        if stop_decision["should_stop"]:
            stop_rules_fired = stop_decision["stop_rules_fired"]
            break

    state.evidence_gap_records = all_gaps
    state.followup_retrieval_results = followup_results_all
    state.challenger_retrieval_results = challenger_results_all
    state.readjudication_deltas = readjudication_deltas_all
    if not round_summaries:
        state.followup_retrieval_results = []
        state.challenger_retrieval_results = []
        state.readjudication_deltas = []
        state.adaptive_reasoning_summary = build_adaptive_summary(
            gaps=[],
            followup_results=[],
            challenger_results=[],
            readjudication_deltas=[],
            evidence_items=evidence_items,
        )
        state.adaptive_reasoning_summary.update(
            {
                "mode": str(getattr(retrieval_client, "mode", "fallback")).lower(),
                "rounds_run": 0,
                "max_rounds": max_rounds,
                "retrieval_budget_total": retrieval_budget_total,
                "retrieval_budget_remaining": retrieval_budget_total,
                "round_summaries": [],
                "stop_rules_fired": stop_rules_fired or ["no_meaningful_new_evidence_added", "round_converged_without_gaps"],
            }
        )
        state.node_progress.append("adaptive_reasoner")
        return state

    state.adaptive_reasoning_summary = build_adaptive_summary(
        gaps=all_gaps,
        followup_results=followup_results_all,
        challenger_results=challenger_results_all,
        readjudication_deltas=readjudication_deltas_all,
        evidence_items=evidence_items,
    )
    state.adaptive_reasoning_summary.update(
        {
            "mode": str(getattr(retrieval_client, "mode", "fallback")).lower(),
            "rounds_run": len(round_summaries),
            "max_rounds": max_rounds,
            "retrieval_budget_total": retrieval_budget_total,
            "retrieval_budget_remaining": retrieval_budget_remaining,
            "round_summaries": round_summaries,
            "stop_rules_fired": stop_rules_fired or (round_summaries[-1].get("stop_rules_fired", []) if round_summaries else []),
        }
    )
    state.evidence_package["evidence"] = evidence_items
    state.evidence_packet_ids = [row.get("evidence_id") for row in evidence_items if row.get("evidence_id")]

    if tracer is not None:
        tracer.trace(
            "adaptive_reasoning:completed",
            {
                "run_id": state.run_id,
                "gaps": len(all_gaps),
                "followup_queries": len(followup_results_all),
                "challenger_queries": len(challenger_results_all),
                "claims_changed": state.adaptive_reasoning_summary.get("claims_changed_after_followup", 0),
                "rounds_run": state.adaptive_reasoning_summary.get("rounds_run"),
                "stop_rules_fired": state.adaptive_reasoning_summary.get("stop_rules_fired", []),
            },
        )

    state.node_progress.append("adaptive_reasoner")
    return state


def _run_targeted_stage(
    *,
    round_index: int,
    stage: str,
    run_id: str,
    project_id: str | None,
    retrieval_client,
    gaps: list[dict[str, Any]],
    evidence_items: list[dict[str, Any]],
    evidence_by_id: dict[str, dict[str, Any]],
    claim_to_new_evidence: dict[str, list[str]],
    seen_novelty: dict[str, str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    results: list[dict[str, Any]] = []
    ingestions: list[dict[str, Any]] = []
    for index, gap in enumerate(gaps, start=1):
        query = gap["suggested_followup_query"] if stage == "followup" else gap["suggested_challenger_query"]
        hits = retrieval_client.query(query, limit=3, project_id=project_id)
        ranked_hits = sorted(rerank(query, hits), key=lambda packet: (-float(packet.score), packet.evidence_id))
        refs: list[dict[str, Any]] = []
        for rank, packet in enumerate(ranked_hits[:2], start=1):
            ingestion = _ingest_adaptive_evidence(
                packet=packet,
                stage=stage,
                gap=gap,
                run_id=run_id,
                evidence_items=evidence_items,
                evidence_by_id=evidence_by_id,
                claim_to_new_evidence=claim_to_new_evidence,
                seen_novelty=seen_novelty,
            )
            ingestions.append(ingestion)
            refs.append(_evidence_ref(packet=packet, rank=rank, stage=stage, novelty=ingestion["novelty_label"]))
        results.append(
            {
                "query_id": f"round-{round_index}:{stage}:{index}:{gap['gap_id']}",
                "round_index": round_index,
                "stage": stage,
                "gap_id": gap["gap_id"],
                "hypothesis_id": gap["hypothesis_id"],
                "claim_id": gap["claim_id"],
                "query": query,
                "evidence_refs": refs,
                "result_count": len(refs),
            }
        )
    return results, ingestions


def _ingest_adaptive_evidence(
    *,
    packet: EvidencePacket,
    stage: str,
    gap: dict[str, Any],
    run_id: str,
    evidence_items: list[dict[str, Any]],
    evidence_by_id: dict[str, dict[str, Any]],
    claim_to_new_evidence: dict[str, list[str]],
    seen_novelty: dict[str, str],
) -> dict[str, Any]:
    evidence_id = packet.evidence_id
    claim_id = str(gap["claim_id"])
    claim_to_new_evidence.setdefault(claim_id, [])
    if evidence_id in evidence_by_id:
        existing = evidence_by_id[evidence_id]
        existing.setdefault("adaptive_links", [])
        existing["adaptive_links"].append({"stage": stage, "gap_id": gap["gap_id"], "claim_id": claim_id})
        if evidence_id not in claim_to_new_evidence[claim_id]:
            claim_to_new_evidence[claim_id].append(evidence_id)
        novelty_label = seen_novelty.get(evidence_id, "duplicate_evidence")
        return {"evidence_id": evidence_id, "novelty_label": novelty_label, "added_new_item": False}
    rank = len(evidence_items) + 1
    snippet = packet.text[:280]
    item = {
        "evidence_id": evidence_id,
        "rank": rank,
        "title": packet.title,
        "snippet": snippet,
        "chunk_summary": snippet,
        "text_length": len(packet.text),
        "ranking": {"score": float(packet.score), "retrieval_mode": packet.retrieval_mode},
        "source": {
            "source_identifier": f"{packet.source_type}:{packet.source_id}",
            "source_id": packet.source_id,
            "source_type": packet.source_type,
            "locator": packet.locator,
            "title": packet.title,
        },
        "inclusion_reason": f"Adaptive {stage} retrieval for gap {gap['gap_type']}",
        "backend_metadata": {"retrieval_client_mode": getattr(packet, "retrieval_mode", "unknown")},
        "adaptive_provenance": {
            "stage": stage,
            "gap_id": gap["gap_id"],
            "hypothesis_id": gap["hypothesis_id"],
            "claim_id": claim_id,
            "triggered_by_run_id": run_id,
        },
    }
    novelty = assess_evidence_novelty(packet=item, existing_evidence=evidence_items)
    item["novelty_assessment"] = novelty
    seen_novelty[evidence_id] = novelty["label"]
    evidence_items.append(item)
    evidence_by_id[evidence_id] = item
    claim_to_new_evidence[claim_id].append(evidence_id)
    return {"evidence_id": evidence_id, "novelty_label": novelty["label"], "added_new_item": True}


def _evidence_ref(*, packet: EvidencePacket, rank: int, stage: str, novelty: str) -> dict[str, Any]:
    return {
        "evidence_id": packet.evidence_id,
        "rank": rank,
        "score": float(packet.score),
        "source_identifier": f"{packet.source_type}:{packet.source_id}",
        "retrieval_mode": packet.retrieval_mode,
        "label": "challenger" if stage == "challenger" else "followup",
        "novelty_label": novelty,
    }


def _update_per_hypothesis_refs(*, state: RunState, evidence_by_id: dict[str, dict[str, Any]]) -> None:
    per_hypothesis = state.evidence_package.get("per_hypothesis_evidence", [])
    rows_by_hyp = {row.get("hypothesis_id"): row for row in per_hypothesis if isinstance(row, dict)}
    for hypothesis in state.hypotheses:
        hypothesis_id = hypothesis.get("hypothesis_id")
        row = rows_by_hyp.get(hypothesis_id)
        if not row:
            continue
        refs = list(row.get("evidence_refs", []))
        existing_ids = {item.get("evidence_id") for item in refs}
        for evidence_id in hypothesis.get("evidence_ids", []):
            if evidence_id in existing_ids or evidence_id not in evidence_by_id:
                continue
            evidence_item = evidence_by_id[evidence_id]
            refs.append(
                {
                    "evidence_id": evidence_id,
                    "rank": len(refs) + 1,
                    "score": float(evidence_item.get("ranking", {}).get("score", 0.0)),
                    "source_identifier": evidence_item.get("source", {}).get("source_identifier"),
                    "inclusion_reason": evidence_item.get("inclusion_reason"),
                    "label": evidence_item.get("adaptive_provenance", {}).get("stage", "initial"),
                    "gap_id": evidence_item.get("adaptive_provenance", {}).get("gap_id"),
                }
            )
        row["evidence_refs"] = refs


def _build_novelty_breakdown(rows: list[dict[str, Any]]) -> dict[str, int]:
    breakdown = {
        "truly_new_evidence": 0,
        "duplicate_evidence": 0,
        "lexical_near_duplicate_noise": 0,
        "low_impact_evidence": 0,
    }
    for row in rows:
        label = str(row.get("novelty_label", ""))
        if label in breakdown:
            breakdown[label] += 1
    return breakdown
