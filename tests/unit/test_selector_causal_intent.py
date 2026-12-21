"""Selector must preserve assessed causal intent when replacing ranked claims."""

from services.orchestrator.nodes import selector
from services.orchestrator.state import ClaimRef, RunState


def _state(causal_status):
    run = RunState(run_id="local", user_query="What effect does X have?", project_id="test")
    run.candidate_claims = [ClaimRef(claim_id="original", text="Causal question", causal_status=causal_status)]
    run.hypotheses = [{"hypothesis_id": "H1", "statement": "Candidate explanation",
                       "support_score": 0.8, "confidence": 0.6}]
    return run


def test_selector_preserves_pending_causal_intent():
    run = selector.run(_state("pending"))
    assert run.candidate_claims[0].causal_status == "pending"


def test_selector_does_not_mark_noncausal_claim_pending():
    run = selector.run(_state("not_applicable"))
    assert run.candidate_claims[0].causal_status == "not_applicable"
