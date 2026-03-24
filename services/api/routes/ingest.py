from services.api.deps import retrieval_store
from services.orchestrator.state import IngestRequest
from services.retrieval.chunking import semantic_chunk


def ingest_documents(req: IngestRequest) -> dict:
    total = 0
    for doc in req.documents:
        chunks = semantic_chunk(doc.get("text", ""))
        packets = retrieval_store.ingest_chunks(doc["doc_id"], doc.get("title", doc["doc_id"]), chunks, doc.get("metadata", {}))
        total += len(packets)
    return {"status": "ok", "chunks_ingested": total}
