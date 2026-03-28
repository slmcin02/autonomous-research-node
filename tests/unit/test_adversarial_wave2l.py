from __future__ import annotations

from services.orchestrator.adversarial import CRITIC_ROLES, build_adversarial_bundle


def _hypothesis(hid: str, confidence: float, contradiction: str, verdict: str = "mixed") -> dict:
    return {
        "hypothesis_id": hid,
        "statement": f"Hypothesis {hid}",
        "final_confidence": confidence,
        "final_support_score": confidence,
        "claim_ledger": [
            {
                "claim_id": f"{hid}-c1",
                "verdict": verdict,
                "contradiction_severity": contradiction,
                "coverage_score": 0.4,
            }
        ],
    }


def test_adversarial_bundle_generates_bounded_reports() -> None:
    bundle = build_adversarial_bundle(
        run_id="run1",
        query="test query",
        hypotheses=[_hypothesis("h1", 0.72, "major", "unresolved"), _hypothesis("h2", 0.69, "minor", "supported")],
        ranking=[{"rank": 1, "hypothesis_id": "h1"}, {"rank": 2, "hypothesis_id": "h2"}],
        selected_hypothesis_id="h1",
        carryover_unresolved_items=[{"mapped_current_claim_id": "h1-c1"}],
        evidence_gap_records=[{"gap_id": "g1"}],
        artifact_schema_version="v-test",
    )

    critic = bundle["adversarial_critic_report"]
    assert critic["objection_count"] == len(CRITIC_ROLES)
    assert set(critic["critic_roles"]) == set(CRITIC_ROLES)

    anti = bundle["anti_self_confirmation_report"]
    assert "strongest_objection_not_yet_resolved" in anti["checks"]
    assert "winner_changed_after_adversarial_review" in anti["checks"]

    score = bundle["adversarial_score_summary"]
    assert score["self_confirmation_risk"] >= 0.0
    assert score["winner_stability_under_attack"] <= 1.0


def test_winner_survival_report_links_pre_post() -> None:
    bundle = build_adversarial_bundle(
        run_id="run2",
        query="test query",
        hypotheses=[_hypothesis("h1", 0.82, "major", "unresolved"), _hypothesis("h2", 0.80, "none", "supported")],
        ranking=[{"rank": 1, "hypothesis_id": "h1"}, {"rank": 2, "hypothesis_id": "h2"}],
        selected_hypothesis_id="h1",
        carryover_unresolved_items=[{"mapped_current_claim_id": "h1-c1"} for _ in range(3)],
        evidence_gap_records=[{"gap_id": "g1"}, {"gap_id": "g2"}],
        artifact_schema_version="v-test",
    )
    winner = bundle["winner_survival_report"]
    assert winner["pre_adversarial_winner_hypothesis_id"] == "h1"
    assert winner["post_adversarial_winner_hypothesis_id"] in {"h1", "h2"}
    assert isinstance(winner["winner_changed_after_adversarial_review"], bool)
