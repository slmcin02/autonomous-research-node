from __future__ import annotations

import math
import os

from services.orchestrator.state import EvidencePacket


def _lexical_score(query: str, text: str) -> float:
    terms = [t.lower() for t in query.split() if t.strip()]
    if not terms:
        return 0.0
    lowered = text.lower()
    overlap = sum(1 for term in terms if term in lowered)
    return overlap / len(terms)


def rerank(query: str, packets: list[EvidencePacket]) -> list[EvidencePacket]:
    """Cross-encoder reranking when available, with strict validation and lexical fallback."""
    if not packets:
        return []

    model_name = os.getenv("ARN_RERANK_MODEL", "cross-encoder/ms-marco-MiniLM-L-6-v2")
    cross_encoder_scores: list[float] | None = None
    if os.getenv("ARN_USE_REAL_RERANK", "true").lower() == "true":
        try:
            from sentence_transformers import CrossEncoder

            model = CrossEncoder(model_name)
            pairs = [[query, p.text] for p in packets]
            predicted = model.predict(pairs)
            candidate = [float(v) for v in predicted]
            if len(candidate) == len(packets) and all(math.isfinite(v) for v in candidate):
                cross_encoder_scores = candidate
        except Exception:
            cross_encoder_scores = None

    for idx, packet in enumerate(packets):
        lexical = _lexical_score(query, packet.text)
        base_score = packet.score if math.isfinite(packet.score) else 0.0
        if cross_encoder_scores is not None:
            packet.score = (0.8 * cross_encoder_scores[idx]) + (0.2 * lexical)
        else:
            packet.score = (0.2 * base_score) + (0.8 * lexical)

    return sorted(packets, key=lambda x: x.score, reverse=True)
