from services.orchestrator.state import ClaimRef, RunState
from services.storage.provenance import stable_id


def run(state: RunState) -> RunState:
    text = f"Claim about: {state.user_query}"
    top_evidence = state.evidence_package.get("evidence", [])[:3]
    synthesis = {
        "run_id": state.run_id,
        "query": state.user_query,
        "summary": f"Synthesized {len(top_evidence)} top evidence items for the research question.",
        "key_points": [f"{item.get('title')}: {item.get('text', '')[:160]}" for item in top_evidence],
        "open_questions": [] if top_evidence else ["No evidence retrieved; ingestion or query decomposition should be reviewed."],
    }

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
    state.synthesis_output = synthesis
    state.analyst_notes = "Generated candidate claim and synthesis output from retrieved evidence"
    state.node_progress.append("analyst")
    return state
