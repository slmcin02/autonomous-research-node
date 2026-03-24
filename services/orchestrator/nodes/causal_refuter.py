from services.orchestrator.state import RunState
from services.causal.dowhy_runner import estimate_effect


def run(state: RunState, duck_client) -> RunState:
    for claim in state.candidate_claims:
        if claim.causal_status == "pending":
            result = estimate_effect("treatment", "outcome")
            claim.causal_status = "estimated"
            state.causal_notes = str(result)
            duck_client.write_metric(state.run_id, "causal_estimate", result["estimate"])
    state.node_progress.append("causal_refuter")
    return state
