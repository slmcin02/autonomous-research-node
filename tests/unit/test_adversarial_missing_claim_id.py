"""Missing prior-run claim aliases must remain absent, not the string 'None'."""

from services.orchestrator.adversarial import _build_alternate_explanations


def test_unmapped_prior_run_claim_is_not_invented():
    result = _build_alternate_explanations(
        pre_winner={"hypothesis_id": "winner", "claim_ledger": []},
        ranking=[],
        hypotheses=[],
        carryover_unresolved_items=[{"source_run_id": "old-run", "mapped_current_claim_id": None}],
        evidence_gap_records=[],
    )
    assert len(result) == 1
    assert result[0]["driving_claim_ids"] == []

def test_duplicate_ranked_hypothesis_yields_one_alternate_explanation():
    result = _build_alternate_explanations(
        pre_winner={"hypothesis_id": "winner", "claim_ledger": []},
        ranking=[
            {"hypothesis_id": "same", "rank": 2},
            {"hypothesis_id": "same", "rank": 3},
        ],
        hypotheses=[{"hypothesis_id": "same", "claim_ledger": [], "confidence": 0.6}],
        carryover_unresolved_items=[],
        evidence_gap_records=[],
    )
    assert [row["alternate_explanation_id"] for row in result] == ["alt:same"]
