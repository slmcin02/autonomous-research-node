from __future__ import annotations

from services.orchestrator.nodes import planner, retriever, selector
from services.orchestrator.research_artifacts import validate_or_raise
from services.orchestrator.state import EvidencePacket, RunState


class _Tracer:
    def trace(self, *_args, **_kwargs):
        return None


class _RetrievalClient:
    mode = "fallback"
    backend = "inmemory"
    retrieval_modes = {"vector": "fallback", "lexical": "fallback"}

    def query(self, query: str, limit: int = 5):
        del limit
        if "alternative contextual assumptions" in query:
            scores = [0.1, 0.18, 0.22]
        elif "mediating mechanisms" in query:
            scores = [0.45, 0.42, 0.39]
        else:
            scores = [0.81, 0.72, 0.66]
        packets = []
        for idx, score in enumerate(scores, start=1):
            evidence_text = (
                f"Irrelevant archival note {idx} with no lexical overlap."
                if "alternative contextual assumptions" in query
                else f"Evidence text {idx} for {query}"
            )
            packets.append(
                EvidencePacket(
                    evidence_id=f"e_{idx}_{abs(hash(query)) % 1000}",
                    source_type="doc",
                    source_id=f"doc_{idx}",
                    title=f"Doc {idx}",
                    locator={"chunk": idx},
                    text=evidence_text,
                    score=score,
                    retrieval_mode="fallback",
                    timestamp_ingested="2026-03-26T00:00:00+00:00",
                )
            )
        return packets


class _GraphClient:
    mode = "fallback"
    backend = "networkx"

    def add_edge(self, *_args, **_kwargs):
        return None

    def search_related(self, _run_id: str):
        return []


def _state() -> RunState:
    state = RunState(run_id="run_wave2", user_query="What is the causal impact of treatment on outcomes?")
    state.run_metadata = {"artifact_schema_version": "2026-03-research-quality-v1"}
    return state


def test_multi_hypothesis_generation_shape() -> None:
    state = planner.run(_state(), memory={"notes": []}, tracer=_Tracer())
    assert len(state.hypotheses) == 3
    required = {
        "hypothesis_id",
        "statement",
        "rationale",
        "status",
        "support_score",
        "confidence",
        "contradiction_flag",
        "coverage_gap",
    }
    for hypothesis in state.hypotheses:
        assert required.issubset(hypothesis.keys())


def test_evidence_scoring_and_contradiction_behavior() -> None:
    state = planner.run(_state(), memory={"notes": []}, tracer=_Tracer())
    state = retriever.run(state, _RetrievalClient(), _GraphClient(), tracer=_Tracer())
    by_statement = {hyp["statement"]: hyp for hyp in state.hypotheses}
    assert by_statement[state.user_query]["evidence_score"] > 0.6
    assert by_statement[state.user_query]["contradiction_flag"] is False
    alt = by_statement[f"{state.user_query} under alternative contextual assumptions"]
    assert alt["evidence_score"] < 0.25
    assert alt["contradiction_flag"] is True


def test_hypothesis_selection_behavior() -> None:
    state = planner.run(_state(), memory={"notes": []}, tracer=_Tracer())
    state = retriever.run(state, _RetrievalClient(), _GraphClient(), tracer=_Tracer())
    state = selector.run(state)
    assert state.selected_hypothesis_id
    assert state.hypothesis_ranking[0]["selected"] is True
    assert state.hypothesis_ranking[0]["hypothesis_id"] == state.selected_hypothesis_id


def test_per_hypothesis_artifacts_validate() -> None:
    payload = {
        "hypotheses": {
            "run_id": "run_wave2",
            "artifact_schema_version": "2026-03-research-quality-v1",
            "hypotheses": [
                {
                    "hypothesis_id": "h1",
                    "statement": "Treatment improves outcomes",
                    "rationale": "Primary framing",
                    "status": "supported",
                    "support_score": 0.8,
                    "confidence": 0.75,
                    "contradiction_flag": False,
                    "coverage_gap": "low",
                }
            ],
            "ranking": [{"hypothesis_id": "h1", "rank": 1}],
            "selected_hypothesis_id": "h1",
        },
        "evidence_package": {
            "run_id": "run_wave2",
            "artifact_schema_version": "2026-03-research-quality-v1",
            "retrieval_mode": "fallback",
            "retrieval_components": {},
            "per_hypothesis_evidence": [
                {
                    "hypothesis_id": "h1",
                    "statement": "Treatment improves outcomes",
                    "evidence_score": 0.8,
                    "confidence": 0.75,
                    "contradiction_flag": False,
                    "coverage_gap": "low",
                    "evidence_refs": [{"evidence_id": "e1", "rank": 1, "score": 0.8}],
                }
            ],
            "evidence": [
                {
                    "evidence_id": "e1",
                    "rank": 1,
                    "source": {"source_id": "s1", "source_type": "doc"},
                    "snippet": "snippet",
                    "inclusion_reason": "reason",
                    "ranking": {"score": 0.8},
                }
            ],
        },
        "synthesis": {
            "run_id": "run_wave2",
            "artifact_schema_version": "2026-03-research-quality-v1",
            "findings": [{"claim": "A", "evidence_ids": ["e1"], "confidence": 0.7}],
            "per_hypothesis_synthesis": [
                {"hypothesis_id": "h1", "findings": [], "claims": [], "open_questions": [], "confidence": 0.7}
            ],
            "claims": [{"claim_id": "c1"}],
        },
        "critique": {
            "run_id": "run_wave2",
            "artifact_schema_version": "2026-03-research-quality-v1",
            "weaknesses": [],
            "uncertainty_flags": [],
            "missing_evidence": [],
            "low_confidence_claims": [],
            "contradictions": [],
            "per_hypothesis_critique": [
                {
                    "hypothesis_id": "h1",
                    "weaknesses": [],
                    "missing_evidence": [],
                    "contradictions": [],
                    "uncertainty_flags": [],
                    "revision_recommendations": [],
                }
            ],
        },
        "final_result": {
            "run_id": "run_wave2",
            "claims": [],
            "run_metadata": {},
            "selected_hypothesis_id": "h1",
            "hypothesis_ranking": [{"hypothesis_id": "h1"}],
            "artifact_schema_versions": {
                "hypotheses": "2026-03-research-quality-v1",
                "evidence_package": "2026-03-research-quality-v1",
                "synthesis": "2026-03-research-quality-v1",
                "critique": "2026-03-research-quality-v1",
                "final_result": "2026-03-research-quality-v1",
                "run_summary": "2026-03-research-quality-v1",
            },
        },
        "run_summary": {
            "run_id": "run_wave2",
            "artifact_paths": {
                "hypotheses": "h",
                "evidence_package": "e",
                "synthesis": "s",
                "critique": "c",
                "final_result": "f",
                "run_summary": "r",
            },
            "run_metadata": {},
            "generated_at_utc": "2026-03-26T00:00:00+00:00",
        },
    }
    validate_or_raise(payload)
