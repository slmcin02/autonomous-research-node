from services.orchestrator.state import ClaimRef, RunState
from services.storage.provenance import stable_id


def run(state: RunState) -> RunState:
    text = f"Claim about: {state.user_query}"
    top_evidence = state.evidence_package.get("evidence", [])[:3]
    evidence_ids = [item.get("evidence_id") for item in top_evidence if item.get("evidence_id")]
    confidence = 0.72 if state.evidence_packet_ids else 0.45
    findings = [
        {
            "finding_id": f"finding_{idx + 1}",
            "claim": f"Finding {idx + 1}: {item.get('title', 'Untitled evidence')}",
            "evidence_ids": [item.get("evidence_id")],
            "rationale": item.get("inclusion_reason", "Included in top-ranked supporting evidence."),
            "strength": "moderate" if float(item.get("ranking", {}).get("score", 0.0)) >= 0.5 else "weak",
            "confidence": 0.75 if float(item.get("ranking", {}).get("score", 0.0)) >= 0.5 else 0.45,
        }
        for idx, item in enumerate(top_evidence)
    ]
    synthesis = {
        "run_id": state.run_id,
        "query": state.user_query,
        "artifact_schema_version": state.run_metadata.get("artifact_schema_version"),
        "summary": f"Synthesized {len(top_evidence)} top evidence items for the research question.",
        "findings": findings,
        "claims": [
            {
                "claim_id": "primary_claim",
                "claim": text,
                "supporting_evidence_ids": evidence_ids,
                "confidence": confidence,
            }
        ],
        "key_points": [f"{item.get('title')}: {item.get('snippet', '')[:160]}" for item in top_evidence],
        "open_questions": [] if top_evidence else ["No evidence retrieved; ingestion or query decomposition should be reviewed."],
        "run_metadata": state.run_metadata,
    }

    state.candidate_claims = [
        ClaimRef(
            claim_id=stable_id("cl", text),
            text=text,
            status="supported" if state.evidence_packet_ids else "weakly_supported",
            confidence=confidence,
            evidence_ids=state.evidence_packet_ids[:3],
            formalizable="invariant" in state.user_query.lower(),
            causal_status="pending" if any(x in state.user_query.lower() for x in ["cause", "impact", "effect"]) else "not_applicable",
        )
    ]
    state.synthesis_output = synthesis
    state.analyst_notes = "Generated candidate claim and structured synthesis/findings from retrieved evidence"
    state.node_progress.append("analyst")
    return state
