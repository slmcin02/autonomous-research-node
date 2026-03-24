from services.api.routes.ingest import ingest_documents
from services.api.routes.runs import create_run, get_run
from services.orchestrator.state import IngestRequest, RunRequest


def test_ingest_then_run_flow():
    ingest_documents(IngestRequest(documents=[{
        "doc_id": "integration_doc",
        "title": "Integration",
        "text": "This causal effect and impact evidence supports the claim.",
        "metadata": {"domain": "general"},
    }]))
    run = create_run(RunRequest(query="What effect does treatment cause?"))
    state = get_run(run["run_id"])
    assert state["archive_id"] is not None
    assert "archivist" in state["node_progress"]
