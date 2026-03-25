from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


from services.orchestrator.state import EvidencePacket
from services.retrieval.rerank import rerank
from services.storage.provenance import now_iso, stable_id


VECTOR_DIM = 64


def _embed_text(text: str, dim: int = VECTOR_DIM) -> list[float]:
    raw = hashlib.blake2b(text.encode("utf-8"), digest_size=dim).digest()
    return [(byte / 255.0) for byte in raw]


class LanceDBStore:
    """LanceDB-backed hybrid retriever (vector + lexical) with reranking."""

    def __init__(self, base_path: str):
        db_path = Path(base_path)
        db_path.mkdir(parents=True, exist_ok=True)
        try:
            import lancedb
        except Exception as exc:
            raise RuntimeError("LanceDB dependency missing; install project extras for retrieval plane.") from exc
        self._lancedb = lancedb
        self.db = lancedb.connect(str(db_path))
        self.table_name = "documents"
        self.table = self._open_or_create_table()

    def _open_or_create_table(self):
        import pyarrow as pa

        schema = pa.schema(
            [
                pa.field("evidence_id", pa.string()),
                pa.field("source_type", pa.string()),
                pa.field("source_id", pa.string()),
                pa.field("title", pa.string()),
                pa.field("chunk_id", pa.int64()),
                pa.field("text", pa.string()),
                pa.field("vector", pa.list_(pa.float32(), VECTOR_DIM)),
                pa.field("metadata", pa.string()),
                pa.field("timestamp_ingested", pa.string()),
            ]
        )
        names = set(getattr(self.db.list_tables(), "tables", []))
        if self.table_name in names:
            return self.db.open_table(self.table_name)
        return self.db.create_table(self.table_name, schema=schema)

    def ingest_chunks(self, doc_id: str, title: str, chunks: list[str], metadata: dict) -> list[EvidencePacket]:
        rows: list[dict[str, Any]] = []
        packets: list[EvidencePacket] = []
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
            rows.append(
                {
                    "evidence_id": evidence_id,
                    "source_type": "paper",
                    "source_id": doc_id,
                    "title": title,
                    "chunk_id": idx,
                    "text": chunk,
                    "vector": _embed_text(chunk),
                    "metadata": packet.model_dump_json(),
                    "timestamp_ingested": packet.timestamp_ingested,
                }
            )
            packets.append(packet)
        if rows:
            self.table.add(rows)
        return packets

    def query(self, query: str, limit: int = 5) -> list[EvidencePacket]:
        if limit <= 0:
            return []
        vector_hits = self._vector_search(query, limit=max(10, limit * 3))
        lexical_hits = self._lexical_search(query, limit=max(10, limit * 3))
        merged = self._merge_hybrid(vector_hits, lexical_hits)
        reranked = rerank(query, merged)
        return reranked[:limit]

    def _vector_search(self, query: str, limit: int) -> list[EvidencePacket]:
        vec = _embed_text(query)
        results = self.table.search(vec).limit(limit).to_list()
        packets: list[EvidencePacket] = []
        for row in results:
            packet = EvidencePacket(**json.loads(row["metadata"]))
            packet.score = float(1.0 / (1.0 + float(row.get("_distance", 1.0))))
            packets.append(packet)
        return packets

    def _lexical_search(self, query: str, limit: int) -> list[EvidencePacket]:
        terms = [t.lower() for t in query.split() if t.strip()]
        if not terms:
            return []

        # LanceDB table scan for lexical score (keeps storage in Lance; no json shim).
        rows = self.table.to_arrow().to_pylist()
        scored: list[EvidencePacket] = []
        for row in rows:
            text = row["text"].lower()
            overlap = sum(1 for t in terms if t in text)
            if overlap <= 0:
                continue
            packet = EvidencePacket(**json.loads(row["metadata"]))
            packet.score = float(overlap) / len(terms)
            scored.append(packet)
        scored.sort(key=lambda x: x.score, reverse=True)
        return scored[:limit]

    def _merge_hybrid(self, vector_hits: list[EvidencePacket], lexical_hits: list[EvidencePacket]) -> list[EvidencePacket]:
        by_id: dict[str, EvidencePacket] = {}

        for rank, packet in enumerate(vector_hits, start=1):
            existing = by_id.get(packet.evidence_id)
            rrf = 1.0 / (60 + rank)
            if existing is None:
                packet.score = rrf
                by_id[packet.evidence_id] = packet
            else:
                existing.score += rrf

        for rank, packet in enumerate(lexical_hits, start=1):
            existing = by_id.get(packet.evidence_id)
            rrf = 1.0 / (60 + rank)
            if existing is None:
                packet.score = rrf
                by_id[packet.evidence_id] = packet
            else:
                existing.score += rrf

        return sorted(by_id.values(), key=lambda x: x.score, reverse=True)
