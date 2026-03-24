from services.orchestrator.state import ClaimRef, RunState
from services.storage.provenance import stable_id


def run(state: RunState) -> RunState:
    text = f"Claim about: {state.user_query}"
    state.candidate_claims = [
        ClaimRef(
            claim_id=stable_id("cl", text),
            text=text,
            status="supported" if state.evidence_packet_ids else "weakly_supported",
            confidence=0.72 if state.evidence_packet_ids else 0.45,
            evidence_ids=state.evidence_packet_ids[:3],
            formalizable="invariant" in state.user_query.lower(),
            causal_status="pending" if any(x in state.user_query.lower() for x in ["cause", "impact", "effect"]) else "not_applicable",
        )
    ]
    state.analyst_notes = "Generated candidate claim from retrieved evidence"
    state.node_progress.append("analyst")
    return state
