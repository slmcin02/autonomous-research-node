import hmac
import os

try:
    from fastapi import FastAPI, Request
    from fastapi.responses import JSONResponse
except Exception:  # pragma: no cover
    FastAPI = None

from services.api.deps import graph_client, mem0_client, retrieval_store, tracer
from services.api.routes.claims import get_claim
from services.api.routes.ingest import ingest_documents
from services.api.routes.runs import create_run, get_run
from services.api.routes.tools import execute_tool
from services.causal import dowhy_runner, econml_runner
from services.config import get_settings
from services.exec.action_schema import ActionRequest
from services.orchestrator.state import IngestRequest, RunRequest

app = FastAPI(title="Autonomous Research Node") if FastAPI else None


def _runtime_planes() -> dict:
    ate = dowhy_runner.estimate_effect("treatment", "outcome")
    hte = econml_runner.estimate_heterogeneous_effect()
    causal_mode = "real" if ate.get("mode") == "real" and hte.get("mode") == "real" else "fallback"
    return {
        "retrieval": {
            "mode": retrieval_store.mode,
            "backend": retrieval_store.backend,
            "status": retrieval_store.status,
            "last_error": retrieval_store.last_error,
            "blocker": retrieval_store.last_error,
            "components": retrieval_store.retrieval_modes,
        },
        "graph": {
            "mode": graph_client.mode,
            "backend": graph_client.backend,
            "status": graph_client.status,
            "last_error": graph_client.last_error,
            "blocker": graph_client.last_error,
        },
        "memory": {
            "mode": mem0_client.mode,
            "backend": "mem0" if mem0_client.mode == "real" else "in_memory",
            "status": mem0_client.status,
            "last_error": mem0_client.last_error,
            "blocker": mem0_client.last_error,
        },
        "observability": {
            "mode": tracer.mode,
            "backend": tracer.backend,
            "status": tracer.status,
            "last_error": tracer.last_error,
            "blocker": tracer.last_error,
        },
        "causal": {
            "mode": causal_mode,
            "backend": "dowhy+econml" if causal_mode == "real" else "fallback_estimators",
            "status": f"ok_{causal_mode}",
            "last_error": None,
            "blocker": None,
            "components": {
                "dowhy_mode": ate.get("mode", "fallback"),
                "econml_mode": hte.get("mode", "fallback"),
            },
        },
    }


if app:
    @app.middleware("http")
    async def require_owner_token(request: Request, call_next):
        # The only public response is a minimal liveness probe.
        if request.method == "GET" and request.url.path == "/health":
            return await call_next(request)
        token = os.getenv("ARN_API_TOKEN", "")
        if len(token) < 32:
            return JSONResponse({"detail": "API authorization not configured"}, status_code=503)
        supplied = request.headers.get("authorization", "")
        expected = f"Bearer {token}"
        if not hmac.compare_digest(supplied.encode("utf-8"), expected.encode("utf-8")):
            return JSONResponse({"detail": "Unauthorized"}, status_code=401, headers={"WWW-Authenticate": "Bearer"})
        return await call_next(request)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}


    @app.get("/diagnostics/runtime")
    def runtime_diagnostics() -> dict:
        cfg = get_settings()
        return {
            "status": "ok",
            "runtime": {
                "planes": _runtime_planes(),
                "config_diagnostics": cfg.plane_diagnostics(),
            },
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
