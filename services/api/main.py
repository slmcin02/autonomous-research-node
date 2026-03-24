try:
    from fastapi import FastAPI
except Exception:  # pragma: no cover
    FastAPI = None

from services.api.routes.claims import get_claim
from services.api.routes.ingest import ingest_documents
from services.api.routes.runs import create_run, get_run
from services.api.routes.tools import execute_tool
from services.orchestrator.state import IngestRequest, RunRequest
from services.exec.action_schema import ActionRequest

app = FastAPI(title="Autonomous Research Node") if FastAPI else None

if app:
    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}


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
