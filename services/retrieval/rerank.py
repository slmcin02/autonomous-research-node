from services.orchestrator.state import EvidencePacket


def rerank(query: str, packets: list[EvidencePacket]) -> list[EvidencePacket]:
    qlen = max(1, len(query.split()))
    for p in packets:
        p.score = p.score / qlen
    return sorted(packets, key=lambda x: x.score, reverse=True)
