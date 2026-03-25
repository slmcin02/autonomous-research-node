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
    state.evidence_packet_ids = [p.evidence_id for p in packets]
    if packets:
        graph_client.add_edge(state.run_id, "supported_by", packets[0].evidence_id, "retrieval")
        if tracer is not None:
            tracer.trace(
                "graph:add_edge",
                {
                    "run_id": state.run_id,
                    "src": state.run_id,
                    "rel": "supported_by",
                    "dst": packets[0].evidence_id,
                    "graph_mode": getattr(graph_client, "mode", "unknown"),
                    "graph_backend": getattr(graph_client, "backend", "unknown"),
                },
            )
    state.node_progress.append("retriever")
    return state
