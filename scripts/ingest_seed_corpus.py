import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from services.api.routes.ingest import ingest_documents
from services.orchestrator.state import IngestRequest


if __name__ == "__main__":
    docs = [
        {
            "doc_id": "paper_001",
            "title": "Causal Inference for Finance Signals",
            "text": "Causal effect and treatment impact are studied with robust controls and uncertainty intervals.",
            "metadata": {"domain": "finance", "year": 2026},
        },
        {
            "doc_id": "note_001",
            "title": "Audio Feature Notes",
            "text": "Spectral centroid, MFCC and zero crossing rate provide strong evidence for timbre change detection.",
            "metadata": {"domain": "audio", "year": 2026},
        },
    ]
    result = ingest_documents(IngestRequest(documents=docs))
    print(result)
