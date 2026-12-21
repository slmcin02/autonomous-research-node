from services.orchestrator.state import RunState


def run(state: RunState, duck_client, tracer=None) -> RunState:
    """Do not emit fabricated causal effects when observations are missing.

    The causal helper libraries have a synthetic demo-data fallback. This
    orchestrator currently has no verified empirical dataset contract, so
    automatic numerical causal estimation must remain closed until the
    upstream source, variables, and identification assumptions are checked.
    """
    for claim in state.candidate_claims:
        if claim.causal_status == "pending":
            claim.causal_status = "insufficient_data"
            state.causal_notes = (
                "No provenance-validated observations or identification "
                "assumptions supplied; synthetic demo data were not used."
            )
            if tracer is not None:
                tracer.trace(
                    "causal:blocked_missing_dataset",
                    {"run_id": state.run_id, "claim_id": claim.claim_id,
                     "reason": "verified_observations_required"},
                )
    state.node_progress.append("causal_refuter")
    return state
