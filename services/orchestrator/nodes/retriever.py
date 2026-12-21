from services.orchestrator.state import RunState
from services.retrieval.rerank import rerank


def run(state: RunState, retrieval_client, graph_client, tracer=None) -> RunState:
    packets = []
    seen_ids: set[str] = set()
    per_hypothesis: list[dict] = []
    for hypothesis in state.hypotheses:
        hypothesis_query = hypothesis["statement"]
        hypothesis_hits = retrieval_client.query(hypothesis_query, limit=5, project_id=state.project_id)
        ranked_hits = rerank(hypothesis_query, hypothesis_hits)
        ranked_hits = sorted(ranked_hits, key=lambda packet: (-float(packet.score), packet.evidence_id))
        evidence_refs: list[dict] = []
        contradiction_flag = False
        max_score = 0.0
        for hit_rank, packet in enumerate(ranked_hits[:4], start=1):
            if packet.evidence_id not in seen_ids:
                packets.append(packet)
                seen_ids.add(packet.evidence_id)
            score = float(packet.score)
            max_score = max(max_score, score)
            if score < 0.2:
                contradiction_flag = True
            evidence_refs.append(
                {
                    "evidence_id": packet.evidence_id,
                    "rank": hit_rank,
                    "score": score,
                    "source_identifier": f"{packet.source_type}:{packet.source_id}",
                    "inclusion_reason": (
                        "High rerank score and lexical relevance"
                        if score >= 0.5
                        else "Included for coverage of alternative/supporting context"
                    ),
                }
            )
        evidence_score = round(sum(ref["score"] for ref in evidence_refs) / max(len(evidence_refs), 1), 4)
        confidence = round(min(0.95, 0.35 + evidence_score), 4)
        coverage_gap = "low" if len(evidence_refs) >= 3 else "medium" if len(evidence_refs) == 2 else "high"
        support_score = round((evidence_score + max_score) / 2, 4)
        hypothesis.update(
            {
                "status": "supported" if evidence_score >= 0.5 else "mixed" if evidence_refs else "unsupported",
                "support_score": support_score,
                "confidence": confidence,
                "contradiction_flag": contradiction_flag,
                "coverage_gap": coverage_gap,
                "evidence_score": evidence_score,
                "evidence_ids": [ref["evidence_id"] for ref in evidence_refs],
            }
        )
        per_hypothesis.append(
            {
                "hypothesis_id": hypothesis["hypothesis_id"],
                "statement": hypothesis["statement"],
                "evidence_score": evidence_score,
                "confidence": confidence,
                "contradiction_flag": contradiction_flag,
                "coverage_gap": coverage_gap,
                "evidence_refs": evidence_refs,
            }
        )
        if tracer is not None:
            tracer.trace(
                "retrieval:query",
                {
                    "run_id": state.run_id,
                    "query": hypothesis_query,
                    "hypothesis_id": hypothesis["hypothesis_id"],
                    "result_count": len(hypothesis_hits),
                    "mode": getattr(retrieval_client, "mode", "unknown"),
                    "retrieval_modes": getattr(retrieval_client, "retrieval_modes", {}),
                },
            )

    packets = sorted(packets, key=lambda packet: (-float(packet.score), packet.evidence_id))
    state.evidence_packet_ids = [p.evidence_id for p in packets]

    evidence_items = []
    for rank, packet in enumerate(packets[:8], start=1):
        snippet = packet.text[:280]
        score = float(packet.score)
        inclusion_reason = (
            "High rerank score and lexical relevance"
            if score >= 0.5
            else "Included for coverage of alternative/supporting context"
        )
        evidence_items.append(
            {
                "evidence_id": packet.evidence_id,
                "rank": rank,
                "title": packet.title,
                "snippet": snippet,
                "chunk_summary": snippet,
                "text_length": len(packet.text),
                "ranking": {"score": score, "retrieval_mode": packet.retrieval_mode},
                "source": {
                    "source_identifier": f"{packet.source_type}:{packet.source_id}",
                    "source_id": packet.source_id,
                    "source_type": packet.source_type,
                    "locator": packet.locator,
                    "title": packet.title,
                },
                "inclusion_reason": inclusion_reason,
                "backend_metadata": {
                    "retrieval_client_mode": getattr(retrieval_client, "mode", "unknown"),
                    "retrieval_backend": getattr(retrieval_client, "backend", "unknown"),
                },
                "adaptive_provenance": {
                    "stage": "initial",
                    "gap_id": None,
                    "hypothesis_id": None,
                    "claim_id": None,
                },
            }
        )

    graph_edges = []
    for packet in packets[:3]:
        graph_client.add_edge(state.run_id, "supported_by", packet.evidence_id, "retrieval")
        if tracer is not None:
            tracer.trace(
                "graph:add_edge",
                {
                    "run_id": state.run_id,
                    "src": state.run_id,
                    "rel": "supported_by",
                    "dst": packet.evidence_id,
                    "provenance": "retrieval",
                },
            )
        graph_edges.append({"src": state.run_id, "rel": "supported_by", "dst": packet.evidence_id, "provenance": "retrieval"})

    related = graph_client.search_related(state.run_id)
    state.evidence_package = {
        "run_id": state.run_id,
        "query": state.user_query,
        "subqueries": list(state.subqueries),
        "hypothesis_count": len(state.hypotheses),
        "artifact_schema_version": state.run_metadata.get("artifact_schema_version"),
        "retrieval_mode": getattr(retrieval_client, "mode", "unknown"),
        "retrieval_components": getattr(retrieval_client, "retrieval_modes", {}),
        "graph_mode": getattr(graph_client, "mode", "unknown"),
        "evidence": evidence_items,
        "per_hypothesis_evidence": per_hypothesis,
        "graph_context": related,
        "graph_edges_written": graph_edges,
        "run_metadata": state.run_metadata,
    }

    if tracer is not None:
        tracer.trace(
            "retrieval:evidence_package",
            {
                "run_id": state.run_id,
                "evidence_count": len(evidence_items),
                "graph_edges_written": len(graph_edges),
                "graph_related_count": len(related),
            },
        )

    state.node_progress.append("retriever")
    return state
