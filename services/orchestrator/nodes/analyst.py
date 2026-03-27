from services.orchestrator.state import ClaimRef, RunState
from services.storage.provenance import stable_id


def run(state: RunState) -> RunState:
    text = f"Claim about: {state.user_query}"
    top_evidence = state.evidence_package.get("evidence", [])[:3]
    evidence_by_id = {item.get("evidence_id"): item for item in state.evidence_package.get("evidence", []) if item.get("evidence_id")}
    evidence_ids = [item.get("evidence_id") for item in top_evidence if item.get("evidence_id")]
    confidence = 0.72 if state.evidence_packet_ids else 0.45
    findings = []
    per_hypothesis_synthesis: list[dict] = []
    for hypothesis in state.hypotheses:
        hyp_evidence_ids = hypothesis.get("evidence_ids", [])
        hyp_findings = [
            {
                "claim": f"{hypothesis['statement']} | evidence: {evidence_by_id[eid].get('title', 'untitled')}",
                "evidence_ids": [eid],
                "confidence": min(0.95, max(0.2, hypothesis.get("confidence", 0.4))),
            }
            for eid in hyp_evidence_ids[:3]
            if eid in evidence_by_id
        ]
        findings.extend(
            {
                "finding_id": stable_id("finding", f"{hypothesis['hypothesis_id']}:{idx}"),
                "claim": finding["claim"],
                "evidence_ids": finding["evidence_ids"],
                "rationale": "Per-hypothesis synthesis derived from mapped retrieval evidence.",
                "strength": "moderate" if finding["confidence"] >= 0.6 else "weak",
                "confidence": finding["confidence"],
                "hypothesis_id": hypothesis["hypothesis_id"],
            }
            for idx, finding in enumerate(hyp_findings, start=1)
        )
        per_hypothesis_synthesis.append(
            {
                "hypothesis_id": hypothesis["hypothesis_id"],
                "statement": hypothesis["statement"],
                "findings": hyp_findings,
                "claims": [f"Support trajectory for {hypothesis['hypothesis_id']}"],
                "open_questions": (
                    []
                    if len(hyp_findings) >= 2
                    else [f"Need broader independent evidence for hypothesis {hypothesis['hypothesis_id']}."]
                ),
                "confidence": hypothesis.get("confidence", 0.4),
            }
        )
        hypothesis["synthesis_v1"] = {
            "hypothesis_id": hypothesis["hypothesis_id"],
            "statement": hypothesis["statement"],
            "findings": hyp_findings,
            "claims": [f"Support trajectory for {hypothesis['hypothesis_id']}"],
            "open_questions": (
                []
                if len(hyp_findings) >= 2
                else [f"Need broader independent evidence for hypothesis {hypothesis['hypothesis_id']}."]
            ),
            "confidence": hypothesis.get("confidence", 0.4),
        }
    synthesis = {
        "run_id": state.run_id,
        "query": state.user_query,
        "artifact_schema_version": state.run_metadata.get("artifact_schema_version"),
        "summary": f"Synthesized {len(state.hypotheses)} hypotheses with mapped evidence packages.",
        "findings": findings,
        "per_hypothesis_synthesis": per_hypothesis_synthesis,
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
