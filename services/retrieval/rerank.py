from __future__ import annotations

import math
import os

from services.orchestrator.state import EvidencePacket
from services.retrieval.hybrid_components import tokenize


def _lexical_score(query: str, text: str) -> float:
    terms = tokenize(query)
    if not terms:
        return 0.0
    text_terms = set(tokenize(text))
    overlap = sum(1 for term in terms if term in text_terms)
    return overlap / len(terms)


def _normalize(scores: list[float]) -> list[float]:
    if not scores:
        return []
    lo, hi = min(scores), max(scores)
    if not math.isfinite(lo) or not math.isfinite(hi):
        return [0.0 for _ in scores]
    if hi - lo < 1e-9:
        return [0.5 for _ in scores]
    return [(s - lo) / (hi - lo) for s in scores]


def rerank(query: str, packets: list[EvidencePacket]) -> list[EvidencePacket]:
    """Cross-encoder reranking when available, with strict validation and lexical fallback."""
    if not packets:
        return []

    model_name = os.getenv("ARN_RERANK_MODEL", "cross-encoder/ms-marco-MiniLM-L-12-v2")
    min_lexical_score = float(os.getenv("ARN_RERANK_MIN_LEXICAL_SCORE", "0.15"))
    cross_encoder_scores: list[float] | None = None
    if os.getenv("ARN_USE_REAL_RERANK", "true").lower() == "true":
        try:
            from sentence_transformers import CrossEncoder

            model = CrossEncoder(model_name)
            pairs = [[query, p.text] for p in packets]
            predicted = model.predict(pairs)
            candidate = [float(v) for v in predicted]
            if len(candidate) == len(packets) and all(math.isfinite(v) for v in candidate):
                cross_encoder_scores = _normalize(candidate)
        except Exception:
            cross_encoder_scores = None

    for idx, packet in enumerate(packets):
        lexical = _lexical_score(query, packet.text)
        base_score = packet.score if math.isfinite(packet.score) else 0.0
        if cross_encoder_scores is not None:
            packet.score = (0.75 * cross_encoder_scores[idx]) + (0.25 * lexical)
        else:
            packet.score = (0.3 * base_score) + (0.7 * lexical)
        if lexical < min_lexical_score:
            packet.score *= 0.35

    return sorted(packets, key=lambda x: x.score, reverse=True)
