from services.orchestrator.state import EvidencePacket
from services.retrieval.hybrid_components import InMemoryBM25
from services.retrieval.rerank import rerank


def _packet(evidence_id: str, text: str, score: float = 0.0) -> EvidencePacket:
    return EvidencePacket(
        evidence_id=evidence_id,
        source_type="paper",
        source_id="doc",
        title="title",
        locator={"chunk": 0},
        text=text,
        score=score,
        retrieval_mode="test",
        timestamp_ingested="2026-01-01T00:00:00+00:00",
        metadata={},
    )


def test_bm25_prefers_higher_term_coverage():
    bm25 = InMemoryBM25()
    packets = [
        _packet("a", "causal effect treatment evidence"),
        _packet("b", "causal mention only"),
    ]
    ranked = bm25.score("causal effect treatment", packets, limit=2)
    assert ranked[0].evidence_id == "a"


def test_rerank_falls_back_to_lexical_when_cross_encoder_disabled(monkeypatch):
    monkeypatch.setenv("ARN_USE_REAL_RERANK", "false")
    packets = [_packet("a", "contains causal effect", score=0.1), _packet("b", "irrelevant", score=0.9)]
    ranked = rerank("causal effect", packets)
    assert ranked[0].evidence_id == "a"


def test_rerank_penalizes_low_lexical_overlap(monkeypatch):
    monkeypatch.setenv("ARN_USE_REAL_RERANK", "false")
    monkeypatch.setenv("ARN_RERANK_MIN_LEXICAL_SCORE", "0.5")
    packets = [_packet("a", "causal effect treatment", score=0.2), _packet("b", "totally unrelated", score=0.95)]
    ranked = rerank("causal effect", packets)
    assert ranked[0].evidence_id == "a"
