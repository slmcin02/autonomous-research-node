from services.orchestrator.state import RunState
from services.retrieval.rerank import rerank


def run(state: RunState, retrieval_client, graph_client) -> RunState:
    packets = []
    for q in state.subqueries:
        packets.extend(retrieval_client.query(q, limit=5))
    packets = rerank(state.user_query, packets)
    state.evidence_packet_ids = [p.evidence_id for p in packets]
    if packets:
        graph_client.add_edge(state.run_id, "supported_by", packets[0].evidence_id, "retrieval")
    state.node_progress.append("retriever")
    return state
