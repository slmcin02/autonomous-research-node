from __future__ import annotations

from pathlib import Path
from typing import Any

from services.orchestrator.state import EvidencePacket
from services.retrieval.embeddings import EmbeddingProviderFactory, LocalHashEmbeddingProvider
from services.retrieval.hybrid_components import InMemoryBM25, LanceFTSRetriever, LanceVectorRetriever, RankFusion
from services.retrieval.rerank import rerank
from services.storage.provenance import now_iso, stable_id


class RetrievalAdapter:
    mode: str = "unknown"

    def ingest_chunks(self, doc_id: str, title: str, chunks: list[str], metadata: dict) -> list[EvidencePacket]:
        raise NotImplementedError

    def query(self, query: str, limit: int = 5) -> list[EvidencePacket]:
        raise NotImplementedError

    @property
    def retrieval_modes(self) -> dict[str, str]:
        return {}


class IncompatibleVectorSchemaError(ValueError):
    """Persisted embedding schema is unsafe to query with the configured model."""


class LanceDBRetrievalAdapter(RetrievalAdapter):
    mode = "real"

    def __init__(self, base_path: str):
        import lancedb
        import pyarrow as pa

        self._pa = pa
        db_path = Path(base_path)
        db_path.mkdir(parents=True, exist_ok=True)
        self.db = lancedb.connect(str(db_path))
        self.table_name = "documents"
        self.embedder = EmbeddingProviderFactory.create()
        self.embedding_dim = self._embedding_dimension()
        self.table = self._open_or_create_table()

        self.dense = LanceVectorRetriever(self.table, self.embedder)
        self.lexical = LanceFTSRetriever(self.table)
        self.fusion = RankFusion()
        self._ensure_lexical_index()

    @property
    def retrieval_modes(self) -> dict[str, str]:
        return {
            "backend": "lancedb",
            "embedding": f"{self.embedder.mode}:{getattr(self.embedder, 'provider', 'unknown')}",
            "dense": "lancedb_vector",
            "lexical": "lancedb_fts",
            "fusion": "rrf",
            "rerank": "cross_encoder_or_fallback",
        }

    def _embedding_dimension(self) -> int:
        # Avoid network inference for local and sentence-transformer models.
        size = getattr(self.embedder, "dim", None)
        if size is None:
            model = getattr(self.embedder, "_model", None)
            get_size = getattr(model, "get_sentence_embedding_dimension", None)
            if callable(get_size):
                size = get_size()
        if size is None:
            # A provider without size metadata requires an explicit probe;
            # never assume a default that could mix incompatible vectors.
            size = len(self.embedder.embed("dimension_probe"))
        if type(size) is not int or not 1 <= size <= 8192:
            raise ValueError("invalid_embedding_dimension")
        return size

    def _open_or_create_table(self):
        pa = self._pa
        schema = pa.schema(
            [
                pa.field("evidence_id", pa.string()),
                pa.field("source_type", pa.string()),
                pa.field("source_id", pa.string()),
                pa.field("title", pa.string()),
                pa.field("chunk_id", pa.int64()),
                pa.field("text", pa.string()),
                pa.field("vector", pa.list_(pa.float32(), list_size=self.embedding_dim)),
                pa.field("metadata", pa.string()),
                pa.field("timestamp_ingested", pa.string()),
            ]
        )
        names = set(getattr(self.db.list_tables(), "tables", []))
        if self.table_name in names:
            table = self.db.open_table(self.table_name)
            vector_type = table.schema.field("vector").type
            if (
                not pa.types.is_fixed_size_list(vector_type)
                or vector_type.list_size != self.embedding_dim
            ):
                raise IncompatibleVectorSchemaError(
                    "incompatible vector schema: persisted table requires an "
                    "offline, backup-verified migration; existing data was not rewritten"
                )
            return table
        return self.db.create_table(self.table_name, schema=schema)

    def _ensure_lexical_index(self) -> None:
        try:
            self.table.create_fts_index("text", replace=False)
        except Exception:
            pass

    def ingest_chunks(self, doc_id: str, title: str, chunks: list[str], metadata: dict) -> list[EvidencePacket]:
        rows: list[dict[str, Any]] = []
        packets: list[EvidencePacket] = []
        for idx, chunk in enumerate(chunks):
            evidence_id = stable_id("ev", f"{doc_id}:{idx}:{chunk}")
            vector = [float(x) for x in self.embedder.embed(chunk)]
            if len(vector) != self.embedding_dim:
                raise ValueError("embedding_dimension_changed_without_migration")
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
                metadata={**metadata, "embedding_mode": self.embedder.mode, "store_mode": self.mode},
            )
            rows.append(
                {
                    "evidence_id": evidence_id,
                    "source_type": "paper",
                    "source_id": doc_id,
                    "title": title,
                    "chunk_id": idx,
                    "text": chunk,
                    "vector": vector,
                    "metadata": packet.model_dump_json(),
                    "timestamp_ingested": packet.timestamp_ingested,
                }
            )
            packets.append(packet)
        if rows:
            self.table.add(rows)
        return packets

    def query(self, query: str, limit: int = 5) -> list[EvidencePacket]:
        dense_hits = self.dense.search(query, limit=max(20, limit * 4))
        lexical_hits = self.lexical.search(query, limit=max(20, limit * 4))
        merged = self.fusion.fuse(dense_hits, lexical_hits)
        return rerank(query, merged)[:limit]


class FallbackRetrievalAdapter(RetrievalAdapter):
    mode = "fallback"

    def __init__(self):
        self.embedder = LocalHashEmbeddingProvider()
        self._packets: list[EvidencePacket] = []
        self._bm25 = InMemoryBM25()

    @property
    def retrieval_modes(self) -> dict[str, str]:
        return {
            "backend": "in_memory",
            "embedding": f"{self.embedder.mode}:{getattr(self.embedder, 'provider', 'unknown')}",
            "dense": "na",
            "lexical": "token_overlap",
            "fusion": "na",
            "rerank": "cross_encoder_or_fallback",
        }

    def ingest_chunks(self, doc_id: str, title: str, chunks: list[str], metadata: dict) -> list[EvidencePacket]:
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
                retrieval_mode="fallback_lexical",
                timestamp_ingested=now_iso(),
                metadata={**metadata, "embedding_mode": self.embedder.mode, "store_mode": self.mode},
            )
            self._packets.append(packet)
            packets.append(packet)
        return packets

    def query(self, query: str, limit: int = 5) -> list[EvidencePacket]:
        scored = self._bm25.score(query, self._packets, limit=max(20, limit * 4))
        return rerank(query, scored)[:limit]


class LanceDBStore:
    """Facade preserving API while making real vs fallback retrieval mode explicit."""

    def __init__(self, base_path: str):
        self.mode = "fallback"
        self.backend = "in_memory"
        self.status = "fallback_in_memory"
        self.last_error: str | None = None
        try:
            self.adapter: RetrievalAdapter = LanceDBRetrievalAdapter(base_path)
            self.mode = self.adapter.mode
            self.backend = "lancedb"
            self.status = "real_lancedb"
        except IncompatibleVectorSchemaError:
            # Data-backed retrieval must not silently degrade to an empty
            # in-memory corpus when an existing table has an older schema.
            raise
        except Exception as exc:
            self.last_error = str(exc)
            self.adapter = FallbackRetrievalAdapter()
            self.mode = self.adapter.mode
            self.backend = "in_memory"
            self.status = "fallback_in_memory"

    @property
    def retrieval_modes(self) -> dict[str, str]:
        return self.adapter.retrieval_modes

    def ingest_chunks(self, doc_id: str, title: str, chunks: list[str], metadata: dict) -> list[EvidencePacket]:
        return self.adapter.ingest_chunks(doc_id, title, chunks, metadata)

    def query(self, query: str, limit: int = 5) -> list[EvidencePacket]:
        return self.adapter.query(query, limit=limit)
