from __future__ import annotations

from services.config import settings
from services.orchestrator.state import RunState
from services.orchestrator.nodes import (
    planner,
    retriever,
    analyst,
    critic,
    causal_refuter,
    formal_verifier,
    executor,
    archivist,
)


class OrchestratorGraph:
    def __init__(self, retrieval_store, duck_client, graph_client, mem0_client, tracer):
        self.retrieval_store = retrieval_store
        self.duck_client = duck_client
        self.graph_client = graph_client
        self.mem0_client = mem0_client
        self.tracer = tracer

    def run(self, state: RunState) -> RunState:
        memory = self.mem0_client.recall(state.project_id)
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
            self.tracer.trace(f"node:{node_name}:start", {"run_id": state.run_id})
            state = fn(state)
            self.tracer.trace(f"node:{node_name}:end", {"run_id": state.run_id})
        self.mem0_client.remember(state.project_id, f"Completed run {state.run_id} for query: {state.user_query}")
        return state
