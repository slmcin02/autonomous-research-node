try:
    from fastapi import FastAPI
except Exception:  # pragma: no cover
    FastAPI = None

from services.api.deps import graph_client, mem0_client, retrieval_store, tracer
from services.api.routes.claims import get_claim
from services.api.routes.ingest import ingest_documents
from services.api.routes.runs import create_run, get_run
from services.api.routes.tools import execute_tool
from services.config import get_settings
from services.exec.action_schema import ActionRequest
from services.orchestrator.state import IngestRequest, RunRequest

app = FastAPI(title="Autonomous Research Node") if FastAPI else None

if app:
    @app.get("/health")
    def health() -> dict:
        cfg = get_settings()
        return {
            "status": "ok",
            "planes": {
                "retrieval": {"mode": retrieval_store.mode, "status": retrieval_store.mode},
                "graph": {"mode": graph_client.mode, "status": graph_client.status, "error": graph_client.last_error},
                "memory": {"mode": mem0_client.mode, "status": mem0_client.status, "error": mem0_client.last_error},
                "observability": {"enabled": tracer.enabled, "status": tracer.status, "error": tracer.last_error},
            },
            "config_diagnostics": cfg.plane_diagnostics(),
        }


    @app.post("/runs")
    def post_runs(req: dict) -> dict:
        return create_run(RunRequest(**req))


    @app.get("/runs/{run_id}")
    def read_run(run_id: str) -> dict:
        return get_run(run_id)


    @app.post("/ingest/documents")
    def post_ingest_documents(req: dict) -> dict:
        return ingest_documents(IngestRequest(**req))


    @app.get("/claims/{claim_id}")
    def read_claim(claim_id: str) -> dict:
        return get_claim(claim_id)


    @app.post("/tools/execute")
    def post_tools_execute(req: dict) -> dict:
        return execute_tool(ActionRequest(**req))
