from __future__ import annotations

from services.orchestrator.nodes import analyst, critic, planner, retriever, reviser, selector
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
    state.run_metadata = {"artifact_schema_version": "2026-03-research-quality-v2-revision"}
    return state


def _run_revision_path() -> RunState:
    state = planner.run(_state(), memory={"notes": []}, tracer=_Tracer())
    state = retriever.run(state, _RetrievalClient(), _GraphClient(), tracer=_Tracer())
    state = analyst.run(state)
    state = critic.run(state)
    state = reviser.run(state)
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
    state = _run_revision_path()
    state = selector.run(state)
    assert state.selected_hypothesis_id
    assert state.hypothesis_ranking[0]["selected"] is True
    assert state.hypothesis_ranking[0]["hypothesis_id"] == state.selected_hypothesis_id
    assert "final_support_score" in state.hypothesis_ranking[0]


def test_revision_rescoring_fields_are_populated() -> None:
    state = _run_revision_path()
    for hypothesis in state.hypotheses:
        assert "synthesis_v1" in hypothesis
        assert "critique_v1" in hypothesis
        assert "synthesis_v2" in hypothesis
        assert "revision_applied" in hypothesis
        assert "final_support_score" in hypothesis
    assert state.synthesis_output["revision_stage"]["enabled"] is True
    assert isinstance(state.critique_output["revision_rescoring"], list)


def test_selector_uses_revised_scores_over_first_pass_scores() -> None:
    state = _run_revision_path()
    first, second = state.hypotheses[0], state.hypotheses[1]
    second["confidence"] = 0.1
    first["support_score"] = 0.9
    first["final_support_score"] = 0.2
    second["support_score"] = 0.6
    second["final_support_score"] = 0.8
    second["final_confidence"] = 0.8
    first["final_confidence"] = 0.2
    state = selector.run(state)
    assert state.selected_hypothesis_id == second["hypothesis_id"]
    assert state.candidate_claims[0].confidence == second["final_confidence"]


def test_per_hypothesis_artifacts_validate() -> None:
    payload = {
        "hypotheses": {
            "run_id": "run_wave2",
            "artifact_schema_version": "2026-03-research-quality-v2-revision",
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
                    "synthesis_v1": {"hypothesis_id": "h1", "claims": ["c1"], "findings": [], "open_questions": [], "confidence": 0.7},
                    "critique_v1": {
                        "hypothesis_id": "h1",
                        "weaknesses": [],
                        "missing_evidence": [],
                        "contradictions": [],
                        "uncertainty_flags": [],
                        "revision_recommendations": [],
                    },
                    "synthesis_v2": {"hypothesis_id": "h1", "revised_claims": ["c1"], "remaining_gaps": [], "confidence": 0.72},
                    "revision_notes": [],
                    "revision_applied": True,
                    "revision_improved_confidence": True,
                    "revision_remaining_gaps": [],
                    "final_support_score": 0.82,
                    "final_confidence": 0.78,
                    "final_contradiction_flag": False,
                    "revision_quality_signals": {"unresolved_issues_v1": 1, "unresolved_issues_v2": 0},
                }
            ],
            "ranking": [{"hypothesis_id": "h1", "rank": 1}],
            "selected_hypothesis_id": "h1",
        },
        "evidence_package": {
            "run_id": "run_wave2",
            "artifact_schema_version": "2026-03-research-quality-v2-revision",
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
            "artifact_schema_version": "2026-03-research-quality-v2-revision",
            "findings": [{"claim": "A", "evidence_ids": ["e1"], "confidence": 0.7}],
            "per_hypothesis_synthesis": [
                {"hypothesis_id": "h1", "findings": [], "claims": [], "open_questions": [], "confidence": 0.7}
            ],
            "revision_stage": {"enabled": True, "per_hypothesis_revision": [{"hypothesis_id": "h1"}]},
            "revision_quality_signals": [{"hypothesis_id": "h1", "unresolved_issues_v1": 1, "unresolved_issues_v2": 0}],
            "claims": [{"claim_id": "c1"}],
        },
        "critique": {
            "run_id": "run_wave2",
            "artifact_schema_version": "2026-03-research-quality-v2-revision",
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
            "revision_rescoring": [
                {
                    "hypothesis_id": "h1",
                    "revision_applied": True,
                    "final_support_score": 0.82,
                    "final_confidence": 0.78,
                    "final_contradiction_flag": False,
                }
            ],
        },
        "final_result": {
            "run_id": "run_wave2",
            "claims": [],
            "run_metadata": {},
            "selected_hypothesis_id": "h1",
            "hypothesis_ranking": [{"hypothesis_id": "h1"}],
            "revision_quality_signals": [{"hypothesis_id": "h1", "unresolved_issues_v1": 1, "unresolved_issues_v2": 0}],
            "artifact_schema_versions": {
                "hypotheses": "2026-03-research-quality-v2-revision",
                "evidence_package": "2026-03-research-quality-v2-revision",
                "synthesis": "2026-03-research-quality-v2-revision",
                "critique": "2026-03-research-quality-v2-revision",
                "final_result": "2026-03-research-quality-v2-revision",
                "run_summary": "2026-03-research-quality-v2-revision",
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
