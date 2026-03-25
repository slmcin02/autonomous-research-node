from __future__ import annotations

from services.config import settings
from services.orchestrator.nodes import (
    analyst,
    archivist,
    causal_refuter,
    critic,
    executor,
    formal_verifier,
    planner,
    retriever,
)
from services.orchestrator.state import RunState


class OrchestratorGraph:
    def __init__(self, retrieval_store, duck_client, graph_client, mem0_client, tracer):
        self.retrieval_store = retrieval_store
        self.duck_client = duck_client
        self.graph_client = graph_client
        self.mem0_client = mem0_client
        self.tracer = tracer

    def run(self, state: RunState) -> RunState:
        self.tracer.start_run(
            run_id=state.run_id,
            payload={
                "query": state.user_query,
                "project_id": state.project_id,
                "modes": {
                    "retrieval": getattr(self.retrieval_store, "mode", "unknown"),
                    "graph": getattr(self.graph_client, "mode", "unknown"),
                    "memory": getattr(self.mem0_client, "mode", "unknown"),
                },
            },
        )
        memory = self.mem0_client.recall(state.project_id)
        self.tracer.trace("memory:recall", {"run_id": state.run_id, "notes": len(memory.get("notes", []))})

        for node_name, fn in [
            ("planner", lambda s: planner.run(s, memory)),
            ("retriever", lambda s: retriever.run(s, self.retrieval_store, self.graph_client)),
            ("analyst", analyst.run),
            ("critic", critic.run),
            ("causal_refuter", lambda s: causal_refuter.run(s, self.duck_client)),
            ("formal_verifier", lambda s: formal_verifier.run(s, settings.artifacts_dir)),
            ("executor", executor.run),
            ("archivist", lambda s: archivist.run(s, settings.artifacts_dir)),
        ]:
            self.tracer.trace_node_start(state.run_id, node_name, {"node_progress": list(state.node_progress)})
            state = fn(state)
            self.tracer.trace_node_end(
                state.run_id,
                node_name,
                {
                    "node_progress": list(state.node_progress),
                    "evidence_count": len(state.evidence_packet_ids),
                    "claim_count": len(state.candidate_claims),
                },
            )

        self.mem0_client.remember(state.project_id, f"Completed run {state.run_id} for query: {state.user_query}")
        self.tracer.trace("memory:remember", {"run_id": state.run_id, "project_id": state.project_id or "default"})
        self.tracer.end_run({"run_id": state.run_id, "archive_id": state.archive_id, "nodes": state.node_progress})
        return state
