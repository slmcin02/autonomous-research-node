from services.orchestrator.policies.confidence import downgrade
from services.orchestrator.state import RunState


def run(state: RunState) -> RunState:
    for claim in state.candidate_claims:
        if len(claim.evidence_ids) < 2:
            claim.status = "weakly_supported"
            claim.confidence = downgrade(claim.confidence)
            claim.uncertainty_notes = "Limited direct evidence count"
    state.critic_notes = "Confidence adjusted where evidence breadth was low"
    state.node_progress.append("critic")
    return state
