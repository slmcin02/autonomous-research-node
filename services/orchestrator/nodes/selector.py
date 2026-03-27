from services.orchestrator.state import ClaimRef, RunState
from services.storage.provenance import stable_id


def run(state: RunState) -> RunState:
    ranked = sorted(
        state.hypotheses,
        key=lambda hyp: (
            -float(hyp.get("support_score", 0.0)),
            -float(hyp.get("confidence", 0.0)),
            1 if hyp.get("contradiction_flag") else 0,
            hyp.get("hypothesis_id", ""),
        ),
    )
    state.hypothesis_ranking = [
        {
            "rank": idx,
            "hypothesis_id": hyp["hypothesis_id"],
            "statement": hyp["statement"],
            "support_score": hyp.get("support_score", 0.0),
            "confidence": hyp.get("confidence", 0.0),
            "contradiction_flag": bool(hyp.get("contradiction_flag", False)),
            "coverage_gap": hyp.get("coverage_gap", "unknown"),
            "selection_rationale": (
                "Higher combined support_score and confidence with lower contradiction risk"
                if idx == 1
                else "Lower ranking due to weaker support/confidence or contradiction risk"
            ),
            "selected": idx == 1,
        }
        for idx, hyp in enumerate(ranked, start=1)
    ]
    winner = ranked[0] if ranked else None
    state.selected_hypothesis_id = winner["hypothesis_id"] if winner else None
    if winner:
        state.candidate_claims = [
            ClaimRef(
                claim_id=stable_id("cl", f"{state.run_id}:{winner['hypothesis_id']}"),
                text=winner["statement"],
                status=winner.get("status", "candidate"),
                confidence=float(winner.get("confidence", 0.0)),
                evidence_ids=list(winner.get("evidence_ids", [])),
            )
        ]
    state.node_progress.append("selector")
    return state
