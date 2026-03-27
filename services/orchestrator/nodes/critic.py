from services.orchestrator.policies.confidence import downgrade
from services.orchestrator.state import RunState


def run(state: RunState) -> RunState:
    checks: list[dict] = []
    weaknesses: list[str] = []
    uncertainty_flags: list[str] = []
    missing_evidence: list[str] = []
    low_confidence_claims: list[str] = []
    contradictions: list[str] = []
    per_hypothesis_critique: list[dict] = []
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

    for hypothesis in state.hypotheses:
        weaknesses_h = []
        missing_h = []
        contradictions_h = []
        uncertainty_h = []
        revision_recommendations = []
        if hypothesis.get("coverage_gap") in {"medium", "high"}:
            weaknesses_h.append("Coverage gap indicates limited breadth of corroborating evidence.")
            missing_h.append("Need additional independent sources or modalities for this hypothesis.")
            revision_recommendations.append("Expand retrieval depth for under-covered facets.")
        if hypothesis.get("contradiction_flag"):
            contradictions_h.append("Low-scoring evidence suggests potential contradiction or weak support.")
            uncertainty_h.append("contradiction_risk")
            revision_recommendations.append("Review conflicting evidence snippets before promoting this hypothesis.")
        if hypothesis.get("confidence", 0.0) < 0.55:
            uncertainty_h.append("low_confidence")
            revision_recommendations.append("Require stronger evidence before selection.")
        critique_v1 = {
            "hypothesis_id": hypothesis["hypothesis_id"],
            "weaknesses": weaknesses_h,
            "missing_evidence": missing_h,
            "contradictions": contradictions_h,
            "uncertainty_flags": uncertainty_h,
            "revision_recommendations": revision_recommendations,
        }
        per_hypothesis_critique.append(critique_v1)
        hypothesis["critique_v1"] = critique_v1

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
        "per_hypothesis_critique": per_hypothesis_critique,
        "overall_assessment": "Evidence-supported with caveats" if weaknesses else "Evidence-supported",
        "verdict": "pass_with_caveats" if any(check["issues"] for check in checks) else "pass",
        "run_metadata": state.run_metadata,
    }
    state.critic_notes = "Confidence adjusted and critique report generated"
    state.node_progress.append("critic")
    return state
