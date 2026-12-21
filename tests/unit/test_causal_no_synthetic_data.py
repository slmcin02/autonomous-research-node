"""An unanswered causal question must not trigger simulated treatment-effect claims."""

from services.orchestrator.nodes import causal_refuter
from services.orchestrator.state import ClaimRef, RunState


class _Duck:
    def __init__(self):
        self.writes = []

    def write_metric(self, run_id, metric, value):
        self.writes.append((run_id, metric, value))


class _Trace:
    def __init__(self):
        self.events = []

    def trace(self, name, payload):
        self.events.append((name, payload))


def test_causal_question_without_verified_dataset_is_not_estimated():
    state = RunState(run_id="r1", user_query="What effect does X have?", project_id="test")
    state.candidate_claims = [
        ClaimRef(claim_id="c1", text="X affects Y", causal_status="pending")
    ]
    duck = _Duck()
    tracer = _Trace()
    result = causal_refuter.run(state, duck, tracer)
    assert result.candidate_claims[0].causal_status == "insufficient_data"
    assert duck.writes == []
    assert "causal:blocked_missing_dataset" in [name for name, _ in tracer.events]
    assert result.causal_notes is not None
    assert "synthetic" in result.causal_notes.lower()
