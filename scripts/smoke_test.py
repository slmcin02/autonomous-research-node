import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from services.api.routes.ingest import ingest_documents
from services.api.routes.runs import create_run, get_run
from services.orchestrator.state import IngestRequest, RunRequest


def main() -> None:
    ingest_documents(
        IngestRequest(
            documents=[
                {
                    "doc_id": "seed",
                    "title": "Seed Paper",
                    "text": "The treatment has measurable causal impact on the target outcome with evidence.",
                    "metadata": {"domain": "general", "project_id": "demo"},
                }
            ]
        )
    )
    run = create_run(RunRequest(query="What is the causal impact of treatment on outcome?", project_id="demo"))
    full = get_run(run["run_id"])
    print({"run": run, "node_progress": full.get("node_progress"), "archive_id": full.get("archive_id")})


if __name__ == "__main__":
    main()
