from services.causal.dowhy_runner import estimate_effect
from services.causal.econml_runner import estimate_heterogeneous_effect
from services.orchestrator.state import RunState


def run(state: RunState, duck_client) -> RunState:
    for claim in state.candidate_claims:
        if claim.causal_status == "pending":
            result = estimate_effect("treatment", "outcome")
            hte = estimate_heterogeneous_effect()
            claim.causal_status = "estimated"
            state.causal_notes = str({"ate": result, "hte": hte})
            duck_client.write_metric(state.run_id, "causal_estimate", result["estimate"])
            duck_client.write_metric(state.run_id, "causal_hte_ate", hte["ate"])
    state.node_progress.append("causal_refuter")
    return state
