from __future__ import annotations

from services.orchestrator.state import EvidencePacket


def rerank(query: str, packets: list[EvidencePacket]) -> list[EvidencePacket]:
    """Cross-encoder reranking when available, lexical-score fallback otherwise."""
    if not packets:
        return []

    try:
        from sentence_transformers import CrossEncoder

        model = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")
        pairs = [[query, p.text] for p in packets]
        scores = model.predict(pairs)
        for packet, score in zip(packets, scores, strict=False):
            packet.score = float(score)
    except Exception:
        terms = {t.lower() for t in query.split() if t.strip()}
        qlen = max(1, len(terms))
        for packet in packets:
            overlap = sum(1 for term in terms if term in packet.text.lower())
            packet.score = (0.6 * packet.score) + (0.4 * (overlap / qlen))

    return sorted(packets, key=lambda x: x.score, reverse=True)
