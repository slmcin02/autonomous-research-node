from __future__ import annotations

import json
from pathlib import Path

from services.orchestrator.state import EvidencePacket
from services.storage.provenance import stable_id, now_iso


class LanceDBStore:
    """JSON-backed stand-in that preserves retrieval-plane isolation."""

    def __init__(self, base_path: str):
        self.file = Path(base_path) / "documents.jsonl"
        self.file.parent.mkdir(parents=True, exist_ok=True)
        if not self.file.exists():
            self.file.touch()

    def ingest_chunks(self, doc_id: str, title: str, chunks: list[str], metadata: dict) -> list[EvidencePacket]:
        packets: list[EvidencePacket] = []
        with self.file.open("a", encoding="utf-8") as f:
            for idx, chunk in enumerate(chunks):
                evidence_id = stable_id("ev", f"{doc_id}:{idx}:{chunk}")
                packet = EvidencePacket(
                    evidence_id=evidence_id,
                    source_type="paper",
                    source_id=doc_id,
                    title=title,
                    locator={"doc_id": doc_id, "chunk_id": idx},
                    text=chunk,
                    score=1.0,
                    retrieval_mode="hybrid",
                    timestamp_ingested=now_iso(),
                    metadata=metadata,
                )
                f.write(packet.model_dump_json() + "\n")
                packets.append(packet)
        return packets

    def query(self, query: str, limit: int = 5) -> list[EvidencePacket]:
        terms = {t.lower() for t in query.split() if t.strip()}
        rows: list[EvidencePacket] = []
        with self.file.open("r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                obj = json.loads(line)
                text = obj["text"].lower()
                score = sum(1 for t in terms if t in text)
                if score:
                    obj["score"] = float(score)
                    rows.append(EvidencePacket(**obj))
        rows.sort(key=lambda x: x.score, reverse=True)
        return rows[:limit]
