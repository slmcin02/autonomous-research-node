from services.orchestrator.policies.confidence import downgrade
from services.orchestrator.state import RunState


def run(state: RunState) -> RunState:
    checks: list[dict] = []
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
        claim_checks["final_status"] = claim.status
        claim_checks["final_confidence"] = claim.confidence
        checks.append(claim_checks)

    state.critique_output = {
        "run_id": state.run_id,
        "query": state.user_query,
        "checks": checks,
        "verdict": "pass_with_caveats" if any(check["issues"] for check in checks) else "pass",
    }
    state.critic_notes = "Confidence adjusted and critique report generated"
    state.node_progress.append("critic")
    return state
