from __future__ import annotations

import json
import math
import re
from typing import Protocol

from services.orchestrator.state import EvidencePacket


class DenseRetriever(Protocol):
    def search(self, query: str, limit: int, *, predicate: str | None = None) -> list[EvidencePacket]: ...


class LexicalRetriever(Protocol):
    def search(self, query: str, limit: int, *, predicate: str | None = None) -> list[EvidencePacket]: ...


_TOKEN_RE = re.compile(r"[a-zA-Z0-9_]+")


def tokenize(text: str) -> list[str]:
    return [t.lower() for t in _TOKEN_RE.findall(text)]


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

    def search(self, query: str, limit: int, *, predicate: str | None = None) -> list[EvidencePacket]:
        vec = self.embedder.embed(query)
        search = self.table.search(vec)
        if predicate is not None:
            search = search.where(predicate, prefilter=True)
        rows = search.limit(limit).to_list()
        packets: list[EvidencePacket] = []
        for row in rows:
            packet = EvidencePacket(**json.loads(row["metadata"]))
            packet.score = float(1.0 / (1.0 + float(row.get("_distance", 1.0))))
            packets.append(packet)
        return packets


class LanceFTSRetriever:
    """Lexical retrieval backed by LanceDB full-text search index, with tokenized fallback scoring."""

    def __init__(self, table):
        self.table = table

    def search(self, query: str, limit: int, *, predicate: str | None = None) -> list[EvidencePacket]:
        try:
            query_terms = tokenize(query)
            query_expr = " ".join(sorted(set(query_terms))) or query
            search = self.table.search(query_expr, query_type="fts")
            if predicate is not None:
                search = search.where(predicate, prefilter=True)
            rows = search.limit(limit).to_list()
        except Exception:
            rows = []
        packets: list[EvidencePacket] = []
        for rank, row in enumerate(rows, start=1):
            packet = EvidencePacket(**json.loads(row["metadata"]))
            packet.score = 1.0 / rank
            packets.append(packet)
        return packets


class InMemoryBM25:
    """Lightweight lexical scorer used by fallback retrieval path."""

    def score(self, query: str, packets: list[EvidencePacket], limit: int) -> list[EvidencePacket]:
        q_terms = tokenize(query)
        if not q_terms:
            return []
        docs = [tokenize(p.text) for p in packets]
        avgdl = sum(len(d) for d in docs) / max(1, len(docs))

        # document frequencies
        df: dict[str, int] = {}
        for d in docs:
            for term in set(d):
                df[term] = df.get(term, 0) + 1

        k1 = 1.2
        b = 0.75
        scored: list[EvidencePacket] = []
        for packet, d in zip(packets, docs, strict=False):
            dl = max(1, len(d))
            tf: dict[str, int] = {}
            for term in d:
                tf[term] = tf.get(term, 0) + 1
            score = 0.0
            for term in q_terms:
                n_qi = df.get(term, 0)
                idf = math.log(1 + (len(docs) - n_qi + 0.5) / (n_qi + 0.5))
                freq = tf.get(term, 0)
                numer = freq * (k1 + 1)
                denom = freq + k1 * (1 - b + (b * dl / max(avgdl, 1e-9)))
                score += idf * (numer / max(denom, 1e-9))
            if score > 0:
                packet.score = score
                scored.append(packet)

        scored.sort(key=lambda p: p.score, reverse=True)
        return scored[:limit]
