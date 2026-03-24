from services.orchestrator.state import RunState
from services.formal.lean_runner import verify_statement


def run(state: RunState, artifacts_dir: str) -> RunState:
    for claim in state.candidate_claims:
        if claim.formalizable:
            result = verify_statement(claim.text, f"{artifacts_dir}/proofs/{state.run_id}")
            state.formal_notes = str(result)
            if result["verified"]:
                claim.status = "formally_verified"
    state.node_progress.append("formal_verifier")
    return state
