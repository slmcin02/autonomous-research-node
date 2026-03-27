from services.api.deps import orchestrator, run_store
from services.orchestrator.state import RunRequest, RunState
from services.storage.provenance import stable_id


def create_run(req: RunRequest) -> dict:
    run_id = stable_id("run", req.query + (req.project_id or ""))
    state = RunState(
        run_id=run_id,
        user_query=req.query,
        project_id=req.project_id,
        bootstrap_prior_run_ids=list(req.prior_run_ids),
        bootstrap_limit=max(1, int(req.bootstrap_limit or 3)),
    )
    final = orchestrator.run(state)
    run_store[run_id] = final.model_dump()
    return {"run_id": run_id, "status": "completed"}


def get_run(run_id: str) -> dict:
    return run_store.get(run_id, {"error": "run not found"})
