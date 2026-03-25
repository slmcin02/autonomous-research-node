from __future__ import annotations

import json
from typing import Protocol

from services.orchestrator.state import EvidencePacket


class DenseRetriever(Protocol):
    def search(self, query: str, limit: int) -> list[EvidencePacket]: ...


class LexicalRetriever(Protocol):
    def search(self, query: str, limit: int) -> list[EvidencePacket]: ...


class RankFusion:
    def fuse(self, dense_hits: list[EvidencePacket], lexical_hits: list[EvidencePacket]) -> list[EvidencePacket]:
        by_id: dict[str, EvidencePacket] = {}

        for rank, packet in enumerate(dense_hits, start=1):
            rrf = 1.0 / (60 + rank)
            existing = by_id.get(packet.evidence_id)
            if existing is None:
                packet.score = rrf
                by_id[packet.evidence_id] = packet
            else:
                existing.score += rrf

        for rank, packet in enumerate(lexical_hits, start=1):
            rrf = 1.0 / (60 + rank)
            existing = by_id.get(packet.evidence_id)
            if existing is None:
                packet.score = rrf
                by_id[packet.evidence_id] = packet
            else:
                existing.score += rrf

        return sorted(by_id.values(), key=lambda x: x.score, reverse=True)


class LanceVectorRetriever:
    def __init__(self, table, embedder):
        self.table = table
        self.embedder = embedder

    def search(self, query: str, limit: int) -> list[EvidencePacket]:
        vec = self.embedder.embed(query)
        rows = self.table.search(vec).limit(limit).to_list()
        packets: list[EvidencePacket] = []
        for row in rows:
            packet = EvidencePacket(**json.loads(row["metadata"]))
            packet.score = float(1.0 / (1.0 + float(row.get("_distance", 1.0))))
            packets.append(packet)
        return packets


class LanceFTSRetriever:
    """Lexical retrieval backed by LanceDB full-text search index (no full-table scan)."""

    def __init__(self, table):
        self.table = table

    def search(self, query: str, limit: int) -> list[EvidencePacket]:
        try:
            rows = self.table.search(query, query_type="fts").limit(limit).to_list()
        except Exception:
            rows = []
        packets: list[EvidencePacket] = []
        for rank, row in enumerate(rows, start=1):
            packet = EvidencePacket(**json.loads(row["metadata"]))
            packet.score = 1.0 / rank
            packets.append(packet)
        return packets
