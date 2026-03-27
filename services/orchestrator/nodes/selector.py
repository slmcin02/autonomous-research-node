from services.orchestrator.state import ClaimRef, RunState
from services.storage.provenance import stable_id


def run(state: RunState) -> RunState:
    ranked = sorted(
        state.hypotheses,
        key=lambda hyp: (
            -float(hyp.get("final_support_score", hyp.get("support_score", 0.0))),
            -float(hyp.get("final_confidence", hyp.get("confidence", 0.0))),
            1 if hyp.get("final_contradiction_flag", hyp.get("contradiction_flag")) else 0,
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
            "final_support_score": hyp.get("final_support_score", hyp.get("support_score", 0.0)),
            "final_confidence": hyp.get("final_confidence", hyp.get("confidence", 0.0)),
            "final_contradiction_flag": bool(
                hyp.get("final_contradiction_flag", hyp.get("contradiction_flag", False))
            ),
            "revision_applied": bool(hyp.get("revision_applied", False)),
            "revision_improved_confidence": bool(hyp.get("revision_improved_confidence", False)),
            "revision_remaining_gaps": list(hyp.get("revision_remaining_gaps", [])),
            "coverage_gap": hyp.get("coverage_gap", "unknown"),
            "selection_rationale": _selection_rationale(hyp, selected=idx == 1),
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
                confidence=float(winner.get("final_confidence", winner.get("confidence", 0.0))),
                evidence_ids=list(winner.get("evidence_ids", [])),
            )
        ]
    state.node_progress.append("selector")
    return state


def _selection_rationale(hypothesis: dict, *, selected: bool) -> str:
    if selected:
        if hypothesis.get("revision_improved_confidence"):
            return (
                "Selected after revision improved confidence while preserving the strongest "
                "final_support_score among alternatives."
            )
        return "Selected because revised scoring held the lead on support and contradiction risk remained manageable."
    return (
        "Rejected because revised outputs remained weaker: lower final_support_score/confidence "
        "or unresolved contradiction and coverage gaps."
    )
