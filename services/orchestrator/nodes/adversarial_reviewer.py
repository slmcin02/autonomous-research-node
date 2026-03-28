from __future__ import annotations

from services.orchestrator.adversarial import build_adversarial_bundle
from services.orchestrator.state import RunState


def run(state: RunState) -> RunState:
    bundle = build_adversarial_bundle(
        run_id=state.run_id,
        query=state.user_query,
        hypotheses=state.hypotheses,
        ranking=state.hypothesis_ranking,
        selected_hypothesis_id=state.selected_hypothesis_id,
        carryover_unresolved_items=state.carryover_unresolved_items,
        evidence_gap_records=state.evidence_gap_records,
        artifact_schema_version=state.run_metadata.get("artifact_schema_version", "unknown"),
    )
    state.adversarial_critic_report = bundle["adversarial_critic_report"]
    state.alternate_explanations = bundle["alternate_explanations"]
    state.anti_self_confirmation_report = bundle["anti_self_confirmation_report"]
    state.adversarial_score_summary = bundle["adversarial_score_summary"]
    state.winner_survival_report = bundle["winner_survival_report"]

    # Winner changes must be explicit and inspectable.
    post_winner = state.winner_survival_report.get("post_adversarial_winner_hypothesis_id")
    if post_winner and post_winner != state.selected_hypothesis_id:
        state.selected_hypothesis_id = post_winner
        for row in state.hypothesis_ranking:
            row["selected"] = row.get("hypothesis_id") == post_winner

    state.node_progress.append("adversarial_reviewer")
    return state
