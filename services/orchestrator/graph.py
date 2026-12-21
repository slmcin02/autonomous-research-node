from __future__ import annotations

from services.config import get_settings
from services.observability.tracing import trace_event
from services.orchestrator.cross_run_memory import build_reused_prior_run_items, load_prior_run_memory_snapshots
from services.orchestrator.nodes import (
    adaptive_reasoner,
    adversarial_reviewer,
    analyst,
    archivist,
    causal_refuter,
    critic,
    executor,
    formal_verifier,
    planner,
    retriever,
    reviser,
    selector,
)
from services.orchestrator.research_artifacts import build_run_metadata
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
        mode_summary = {
            "retrieval": {
                "mode": getattr(self.retrieval_store, "mode", "unknown"),
                "backend": getattr(self.retrieval_store, "backend", "unknown"),
            },
            "graph": {
                "mode": getattr(self.graph_client, "mode", "unknown"),
                "backend": getattr(self.graph_client, "backend", "unknown"),
            },
            "memory": {
                "mode": getattr(self.mem0_client, "mode", "unknown"),
                "backend": getattr(self.mem0_client, "backend", "unknown"),
            },
            "observability": {
                "mode": "real" if getattr(self.tracer, "enabled", False) else "fallback",
                "backend": getattr(self.tracer, "backend", "fallback_tracer"),
            },
        }
        state.run_metadata = build_run_metadata(
            run_id=state.run_id,
            query=state.user_query,
            project_id=state.project_id,
            mode_summary=mode_summary,
            config_snapshot={
                "artifacts_dir": settings.artifacts_dir,
                "graph_backend": settings.graph_backend,
                "embed_provider": settings.embed_provider,
                "use_real_embeddings": settings.use_real_embeddings,
                "use_real_rerank": settings.use_real_rerank,
                "mem0_enabled": settings.mem0_enabled,
                "langfuse_enabled": settings.langfuse_enabled,
            },
        )
        self.tracer.start_run(
            run_id=state.run_id,
            payload={
                "query": state.user_query,
                "project_id": state.project_id,
                "modes": {plane: info.get("mode", "unknown") for plane, info in mode_summary.items()},
                "statuses": {
                    "retrieval": getattr(self.retrieval_store, "mode", "unknown"),
                    "graph": getattr(self.graph_client, "status", "unknown"),
                    "memory": getattr(self.mem0_client, "status", "unknown"),
                    "observability": getattr(self.tracer, "status", "unknown"),
                },
                "run_metadata": state.run_metadata,
            },
        )
        memory = self.mem0_client.recall(state.project_id)
        self.tracer.trace("memory:recall", trace_event("memory:recall", {"run_id": state.run_id, "notes": len(memory.get("notes", []))}))

        prior_snapshots = load_prior_run_memory_snapshots(
            artifacts_dir=settings.artifacts_dir,
            query=state.user_query,
            project_id=state.project_id,
            bootstrap_limit=state.bootstrap_limit,
            explicit_run_ids=state.bootstrap_prior_run_ids or None,
        )
        if state.continuation_source_run_id and not any(
            snap.get("run_id") == state.continuation_source_run_id for snap in prior_snapshots
        ):
            raise ValueError("continuation_source_not_verified_for_project")
        state.prior_run_memory_snapshots = prior_snapshots
        state.reused_artifacts = [
            f"runs/{snap['run_id']}/cross_run_memory_snapshot.json"
            for snap in prior_snapshots
            if snap.get("run_id")
        ]
        state.reused_prior_run_items = build_reused_prior_run_items(snapshots=prior_snapshots, current_query=state.user_query)
        state.carryover_unresolved_items = [
            {
                "source_run_id": row.get("source_run_id"),
                "prior_claim_id": row.get("claim_id"),
                "prior_claim_text": row.get("claim_text"),
                "prior_verdict": row.get("verdict"),
                "carryover_status": "pending_resolution",
            }
            for row in state.reused_prior_run_items.get("watchlist_unresolved_claims", [])
        ]

        for node_name, fn in [
            ("planner", lambda s: planner.run(s, memory, self.tracer)),
            ("retriever", lambda s: retriever.run(s, self.retrieval_store, self.graph_client, self.tracer)),
            ("analyst", analyst.run),
            ("critic", critic.run),
            ("reviser", reviser.run),
            ("adaptive_reasoner", lambda s: adaptive_reasoner.run(s, self.retrieval_store, self.tracer)),
            ("selector", selector.run),
            ("adversarial_reviewer", adversarial_reviewer.run),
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
