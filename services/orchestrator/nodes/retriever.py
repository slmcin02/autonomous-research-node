from services.orchestrator.state import RunState
from services.retrieval.rerank import rerank


def run(state: RunState, retrieval_client, graph_client, tracer=None) -> RunState:
    packets = []
    for q in state.subqueries:
        sub_hits = retrieval_client.query(q, limit=5)
        packets.extend(sub_hits)
        if tracer is not None:
            tracer.trace(
                "retrieval:query",
                {
                    "run_id": state.run_id,
                    "query": q,
                    "result_count": len(sub_hits),
                    "mode": getattr(retrieval_client, "mode", "unknown"),
                    "retrieval_modes": getattr(retrieval_client, "retrieval_modes", {}),
                },
            )

    packets = rerank(state.user_query, packets)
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
            }
        )

    graph_edges = []
    for packet in packets[:3]:
        graph_client.add_edge(state.run_id, "supported_by", packet.evidence_id, "retrieval")
        graph_edges.append({"src": state.run_id, "rel": "supported_by", "dst": packet.evidence_id, "provenance": "retrieval"})

    related = graph_client.search_related(state.run_id)
    state.evidence_package = {
        "run_id": state.run_id,
        "query": state.user_query,
        "subqueries": list(state.subqueries),
        "artifact_schema_version": state.run_metadata.get("artifact_schema_version"),
        "retrieval_mode": getattr(retrieval_client, "mode", "unknown"),
        "retrieval_components": getattr(retrieval_client, "retrieval_modes", {}),
        "graph_mode": getattr(graph_client, "mode", "unknown"),
        "evidence": evidence_items,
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
