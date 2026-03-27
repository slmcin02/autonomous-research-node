from __future__ import annotations

from typing import Any

from services.orchestrator.adaptive_reasoning import (
    apply_adaptive_readjudication,
    build_adaptive_summary,
    detect_evidence_gaps,
)
from services.orchestrator.state import EvidencePacket, RunState
from services.retrieval.rerank import rerank

MAX_FOLLOWUP_QUERIES = 3
MAX_CHALLENGER_QUERIES = 3


def run(state: RunState, retrieval_client, tracer=None) -> RunState:
    gaps = detect_evidence_gaps(state.hypotheses)
    state.evidence_gap_records = gaps
    if not gaps:
        state.followup_retrieval_results = []
        state.challenger_retrieval_results = []
        state.readjudication_deltas = []
        state.adaptive_reasoning_summary = build_adaptive_summary(
            gaps=[],
            followup_results=[],
            challenger_results=[],
            readjudication_deltas=[],
            evidence_items=state.evidence_package.get("evidence", []),
        )
        state.node_progress.append("adaptive_reasoner")
        return state

    followup_gaps = gaps[:MAX_FOLLOWUP_QUERIES]
    challenger_gaps = gaps[:MAX_CHALLENGER_QUERIES]
    evidence_items = list(state.evidence_package.get("evidence", []))
    evidence_by_id = {item.get("evidence_id"): item for item in evidence_items if item.get("evidence_id")}
    claim_to_new_evidence: dict[str, list[str]] = {}

    followup_results = _run_targeted_stage(
        stage="followup",
        run_id=state.run_id,
        retrieval_client=retrieval_client,
        gaps=followup_gaps,
        evidence_items=evidence_items,
        evidence_by_id=evidence_by_id,
        claim_to_new_evidence=claim_to_new_evidence,
    )
    challenger_results = _run_targeted_stage(
        stage="challenger",
        run_id=state.run_id,
        retrieval_client=retrieval_client,
        gaps=challenger_gaps,
        evidence_items=evidence_items,
        evidence_by_id=evidence_by_id,
        claim_to_new_evidence=claim_to_new_evidence,
    )

    _update_per_hypothesis_refs(state=state, evidence_by_id=evidence_by_id)
    _, readjudication_deltas = apply_adaptive_readjudication(
        hypotheses=state.hypotheses,
        evidence_items=evidence_items,
        claim_to_new_evidence=claim_to_new_evidence,
    )
    state.followup_retrieval_results = followup_results
    state.challenger_retrieval_results = challenger_results
    state.readjudication_deltas = readjudication_deltas
    state.adaptive_reasoning_summary = build_adaptive_summary(
        gaps=gaps,
        followup_results=followup_results,
        challenger_results=challenger_results,
        readjudication_deltas=readjudication_deltas,
        evidence_items=evidence_items,
    )
    state.evidence_package["evidence"] = evidence_items
    state.evidence_packet_ids = [row.get("evidence_id") for row in evidence_items if row.get("evidence_id")]

    if tracer is not None:
        tracer.trace(
            "adaptive_reasoning:completed",
            {
                "run_id": state.run_id,
                "gaps": len(gaps),
                "followup_queries": len(followup_results),
                "challenger_queries": len(challenger_results),
                "claims_changed": state.adaptive_reasoning_summary.get("claims_changed_after_followup", 0),
            },
        )

    state.node_progress.append("adaptive_reasoner")
    return state


def _run_targeted_stage(
    *,
    stage: str,
    run_id: str,
    retrieval_client,
    gaps: list[dict[str, Any]],
    evidence_items: list[dict[str, Any]],
    evidence_by_id: dict[str, dict[str, Any]],
    claim_to_new_evidence: dict[str, list[str]],
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for index, gap in enumerate(gaps, start=1):
        query = gap["suggested_followup_query"] if stage == "followup" else gap["suggested_challenger_query"]
        hits = retrieval_client.query(query, limit=3)
        ranked_hits = sorted(rerank(query, hits), key=lambda packet: (-float(packet.score), packet.evidence_id))
        refs: list[dict[str, Any]] = []
        for rank, packet in enumerate(ranked_hits[:2], start=1):
            refs.append(_evidence_ref(packet=packet, rank=rank, stage=stage))
            _ingest_adaptive_evidence(
                packet=packet,
                stage=stage,
                gap=gap,
                run_id=run_id,
                evidence_items=evidence_items,
                evidence_by_id=evidence_by_id,
                claim_to_new_evidence=claim_to_new_evidence,
            )
        results.append(
            {
                "query_id": f"{stage}:{index}:{gap['gap_id']}",
                "stage": stage,
                "gap_id": gap["gap_id"],
                "hypothesis_id": gap["hypothesis_id"],
                "claim_id": gap["claim_id"],
                "query": query,
                "evidence_refs": refs,
                "result_count": len(refs),
            }
        )
    return results


def _ingest_adaptive_evidence(
    *,
    packet: EvidencePacket,
    stage: str,
    gap: dict[str, Any],
    run_id: str,
    evidence_items: list[dict[str, Any]],
    evidence_by_id: dict[str, dict[str, Any]],
    claim_to_new_evidence: dict[str, list[str]],
) -> None:
    evidence_id = packet.evidence_id
    claim_id = str(gap["claim_id"])
    claim_to_new_evidence.setdefault(claim_id, [])
    if evidence_id in evidence_by_id:
        existing = evidence_by_id[evidence_id]
        existing.setdefault("adaptive_links", [])
        existing["adaptive_links"].append({"stage": stage, "gap_id": gap["gap_id"], "claim_id": claim_id})
        if evidence_id not in claim_to_new_evidence[claim_id]:
            claim_to_new_evidence[claim_id].append(evidence_id)
        return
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
    evidence_items.append(item)
    evidence_by_id[evidence_id] = item
    claim_to_new_evidence[claim_id].append(evidence_id)


def _evidence_ref(*, packet: EvidencePacket, rank: int, stage: str) -> dict[str, Any]:
    return {
        "evidence_id": packet.evidence_id,
        "rank": rank,
        "score": float(packet.score),
        "source_identifier": f"{packet.source_type}:{packet.source_id}",
        "retrieval_mode": packet.retrieval_mode,
        "label": "challenger" if stage == "challenger" else "followup",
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
