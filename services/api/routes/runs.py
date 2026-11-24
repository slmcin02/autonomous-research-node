from uuid import uuid4

from services.api.deps import orchestrator, run_store
from services.orchestrator.state import RunRequest, RunState
from services.storage.provenance import stable_id


def create_run(req: RunRequest) -> dict:
    # A query is not an execution identity. Reusing a deterministic ID
    # overwrites previous artifacts and can create self-parenting lineage.
    run_id = stable_id("run", f"{req.query}:{req.project_id or ''}:{uuid4().hex}")
    continuation_source_run_id = req.continue_from_run_id or (req.prior_run_ids[0] if req.prior_run_ids else None)
    bootstrap_ids = list(dict.fromkeys(
        ([continuation_source_run_id] if continuation_source_run_id else []) + list(req.prior_run_ids)
    ))
    state = RunState(
        run_id=run_id,
        user_query=req.query,
        project_id=req.project_id,
        bootstrap_prior_run_ids=bootstrap_ids,
        bootstrap_limit=max(1, int(req.bootstrap_limit or 3)),
        continuation_source_run_id=continuation_source_run_id,
        continuation_rationale=req.continuation_rationale,
        resumed_stages=list(req.resume_stages),
        review_outcome=req.review_outcome,
    )
    final = orchestrator.run(state)
    run_store[run_id] = final.model_dump()
    return {"run_id": run_id, "status": "completed"}


def get_run(run_id: str) -> dict:
    return run_store.get(run_id, {"error": "run not found"})
