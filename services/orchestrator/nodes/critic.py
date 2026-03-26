from services.orchestrator.policies.confidence import downgrade
from services.orchestrator.state import RunState


def run(state: RunState) -> RunState:
    checks: list[dict] = []
    weaknesses: list[str] = []
    uncertainty_flags: list[str] = []
    missing_evidence: list[str] = []
    low_confidence_claims: list[str] = []
    contradictions: list[str] = []
    for claim in state.candidate_claims:
        claim_checks = {
            "claim_id": claim.claim_id,
            "initial_status": claim.status,
            "initial_confidence": claim.confidence,
            "evidence_count": len(claim.evidence_ids),
            "issues": [],
        }
        if len(claim.evidence_ids) < 2:
            claim.status = "weakly_supported"
            claim.confidence = downgrade(claim.confidence)
            claim.uncertainty_notes = "Limited direct evidence count"
            claim_checks["issues"].append("limited_evidence")
            weaknesses.append(f"Claim {claim.claim_id} is weakly supported by fewer than two evidence packets.")
            uncertainty_flags.append("low_evidence_count")
            missing_evidence.append(f"Need at least one independent source for claim {claim.claim_id}.")
        if claim.confidence < 0.6:
            low_confidence_claims.append(claim.claim_id)
            uncertainty_flags.append(f"low_confidence:{claim.claim_id}")
        if claim.opposing_evidence_ids:
            contradictions.append(
                f"Claim {claim.claim_id} has opposing evidence ids: {', '.join(claim.opposing_evidence_ids)}"
            )
        claim_checks["final_status"] = claim.status
        claim_checks["final_confidence"] = claim.confidence
        checks.append(claim_checks)

    state.critique_output = {
        "run_id": state.run_id,
        "query": state.user_query,
        "artifact_schema_version": state.run_metadata.get("artifact_schema_version"),
        "checks": checks,
        "weaknesses": weaknesses,
        "uncertainty_flags": uncertainty_flags,
        "missing_evidence": missing_evidence,
        "low_confidence_claims": low_confidence_claims,
        "contradictions": contradictions,
        "overall_assessment": "Evidence-supported with caveats" if weaknesses else "Evidence-supported",
        "verdict": "pass_with_caveats" if any(check["issues"] for check in checks) else "pass",
        "run_metadata": state.run_metadata,
    }
    state.critic_notes = "Confidence adjusted and critique report generated"
    state.node_progress.append("critic")
    return state
