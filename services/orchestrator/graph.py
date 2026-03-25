from __future__ import annotations

from services.config import get_settings
from services.observability.tracing import trace_event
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
        settings = get_settings()
        self.tracer.start_run(
            run_id=state.run_id,
            payload={
                "query": state.user_query,
                "project_id": state.project_id,
                "modes": {
                    "retrieval": getattr(self.retrieval_store, "mode", "unknown"),
                    "graph": getattr(self.graph_client, "mode", "unknown"),
                    "memory": getattr(self.mem0_client, "mode", "unknown"),
                    "observability": "real" if getattr(self.tracer, "enabled", False) else "fallback",
                },
                "statuses": {
                    "retrieval": getattr(self.retrieval_store, "mode", "unknown"),
                    "graph": getattr(self.graph_client, "status", "unknown"),
                    "memory": getattr(self.mem0_client, "status", "unknown"),
                    "observability": getattr(self.tracer, "status", "unknown"),
                },
            },
        )
        memory = self.mem0_client.recall(state.project_id)
        self.tracer.trace("memory:recall", trace_event("memory:recall", {"run_id": state.run_id, "notes": len(memory.get("notes", []))}))

        for node_name, fn in [
            ("planner", lambda s: planner.run(s, memory, self.tracer)),
            ("retriever", lambda s: retriever.run(s, self.retrieval_store, self.graph_client, self.tracer)),
            ("analyst", analyst.run),
            ("critic", critic.run),
            ("causal_refuter", lambda s: causal_refuter.run(s, self.duck_client, self.tracer)),
            ("formal_verifier", lambda s: formal_verifier.run(s, settings.artifacts_dir, self.tracer)),
            ("executor", lambda s: executor.run(s, self.tracer)),
            ("archivist", lambda s: archivist.run(s, settings.artifacts_dir, self.tracer)),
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
        self.tracer.trace(
            "memory:remember",
            trace_event("memory:remember", {"run_id": state.run_id, "project_id": state.project_id or "default"}),
        )
        self.tracer.end_run({"run_id": state.run_id, "archive_id": state.archive_id, "nodes": state.node_progress})
        return state
