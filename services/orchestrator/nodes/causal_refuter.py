from services.causal.dowhy_runner import estimate_effect
from services.causal.econml_runner import estimate_heterogeneous_effect
from services.orchestrator.state import RunState


def run(state: RunState, duck_client, tracer=None) -> RunState:
    for claim in state.candidate_claims:
        if claim.causal_status == "pending":
            result = estimate_effect("treatment", "outcome")
            hte = estimate_heterogeneous_effect()
            claim.causal_status = "estimated"
            state.causal_notes = str({"ate": result, "hte": hte})
            duck_client.write_metric(state.run_id, "causal_estimate", result["estimate"])
            duck_client.write_metric(state.run_id, "causal_hte_ate", hte["ate"])
            if tracer is not None:
                tracer.trace(
                    "duckdb:write_metrics",
                    {
                        "run_id": state.run_id,
                        "metrics": ["causal_estimate", "causal_hte_ate"],
                        "ate_mode": result.get("mode", "unknown"),
                        "hte_mode": hte.get("mode", "unknown"),
                    },
                )
    state.node_progress.append("causal_refuter")
    return state
