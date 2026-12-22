"""Focused accuracy-first regression tests for Issue #76 adjudication & epistemic rigor."""
from __future__ import annotations

from services.eval.epistemic_challenge import _evaluate_fixture
from services.orchestrator.adjudication import (
    adjudicate_claim_ledger,
    classify_evidence_for_claim,
    source_weight,
    summarize_hypothesis_adjudication,
)
from services.orchestrator.experiment_registry import _cross_domain_synthesis


def test_twenty_syndicated_copies_count_as_one_independent_family() -> None:
    """20 articles copying one primary paper must count as 1 independent family; 1 new dataset -> 2."""
    copies = [
        {
            "evidence_id": f"syndicated_{i}",
            "rank": i,
            "title": f"Syndicated summary #{i}",
            "snippet": "Treatment improves outcomes significantly in primary trial.",
            "source": {
                "source_id": f"blog_{i}",
                "source_type": "web",
                "primary_source_id": "doi:10.1000/primary-trial-01",
                "source_family_id": "fam_primary_trial_01",
            },
            "ranking": {"score": 0.9},
        }
        for i in range(1, 21)
    ]
    ledger_copies_only = adjudicate_claim_ledger(
        hypothesis_id="h_synd",
        claims=["Treatment improves outcomes"],
        evidence_items=copies,
        hypothesis_evidence_ids=[c["evidence_id"] for c in copies],
    )
    row1 = ledger_copies_only[0]
    assert row1["independent_support_families"] == 1
    assert row1["deduplicated_copy_count"] == 19
    assert row1["source_weighted_support"] == source_weight(copies[0])

    independent_dataset = {
        "evidence_id": "indep_dataset_1",
        "rank": 25,
        "title": "Independent replication dataset",
        "snippet": "Independent replication confirms treatment improves outcomes.",
        "source": {
            "source_id": "registry_2",
            "source_type": "peer_review",
            "primary_source_id": "doi:10.1000/indep-dataset-02",
            "source_family_id": "fam_indep_dataset_02",
        },
        "ranking": {"score": 0.72},
    }
    ledger_with_second = adjudicate_claim_ledger(
        hypothesis_id="h_synd",
        claims=["Treatment improves outcomes"],
        evidence_items=[*copies, independent_dataset],
        hypothesis_evidence_ids=[c["evidence_id"] for c in copies] + ["indep_dataset_1"],
    )
    row2 = ledger_with_second[0]
    assert row2["independent_support_families"] == 2
    assert row2["source_weighted_support"] == round(
        source_weight(copies[0]) + source_weight(independent_dataset), 4
    )


def test_irrelevant_low_rank_page_never_classified_as_contradiction() -> None:
    """An irrelevant page with retrieval_score=0.1 and rank=5 must stay IRRELEVANT, never contradicting."""
    item = {
        "evidence_id": "irrel_1",
        "rank": 5,
        "title": "Municipal library hours",
        "snippet": "The downtown branch opens at nine every Monday morning.",
        "source": {"source_id": "s_irrel", "source_type": "web"},
        "ranking": {"score": 0.1},
    }
    res = classify_evidence_for_claim(
        "Treatment improves outcomes",
        item,
        hypothesis_evidence_ids={"irrel_1"},
    )
    assert res.label != "contradicting"
    assert res.entailment_label == "IRRELEVANT"


def test_unrelated_sentence_containing_no_cannot_refute_claim() -> None:
    """A non-claim sentence containing 'no' must not refute an unrelated claim."""
    item = {
        "evidence_id": "unrelated_no",
        "rank": 2,
        "title": "Campus parking bulletin",
        "snippet": "There is no parking permitted on Elm Street during winter snow removal.",
        "source": {"source_id": "s_park", "source_type": "web"},
        "ranking": {"score": 0.5},
    }
    res = classify_evidence_for_claim(
        "Treatment improves outcomes",
        item,
        hypothesis_evidence_ids={"unrelated_no"},
    )
    assert res.label != "contradicting"
    assert res.entailment_label == "IRRELEVANT"


def test_search_rank_and_retrieval_score_do_not_inflate_source_weight() -> None:
    """Search relevance rank and score are retrieval utility only, not evidentiary truth strength."""
    top_ranked = {
        "evidence_id": "a",
        "rank": 1,
        "source": {"source_id": "s1", "source_type": "journal"},
        "ranking": {"score": 0.99},
    }
    low_ranked = {
        "evidence_id": "b",
        "rank": 12,
        "source": {"source_id": "s2", "source_type": "journal"},
        "ranking": {"score": 0.15},
    }
    assert source_weight(top_ranked) == source_weight(low_ranked)


def test_same_facts_cited_by_two_models_count_as_one_family() -> None:
    """Two model summaries citing the same copy_of/primary_source_id count as 1 independent family."""
    items = [
        {
            "evidence_id": "model_a_summary",
            "title": "Model A summary",
            "snippet": "Treatment improves outcomes per primary dataset.",
            "copy_of": "primary_doc_77",
            "source": {"source_id": "model_a", "source_type": "report"},
            "ranking": {"score": 0.85},
        },
        {
            "evidence_id": "model_b_summary",
            "title": "Model B summary",
            "snippet": "Treatment improves outcomes per primary dataset.",
            "primary_source_id": "primary_doc_77",
            "source": {"source_id": "model_b", "source_type": "report"},
            "ranking": {"score": 0.88},
        },
    ]
    ledger = adjudicate_claim_ledger(
        hypothesis_id="h_models",
        claims=["Treatment improves outcomes"],
        evidence_items=items,
        hypothesis_evidence_ids=["model_a_summary", "model_b_summary"],
    )
    assert ledger[0]["independent_support_families"] == 1
    assert ledger[0]["deduplicated_copy_count"] == 1


def test_future_published_source_excluded_by_as_of_timestamp() -> None:
    """A source published after as_of_utc cannot establish a prior prediction."""
    items = [
        {
            "evidence_id": "future_src",
            "title": "Post-event publication",
            "snippet": "Treatment improves outcomes in 2027 follow-up.",
            "published_utc": "2026-12-25T00:00:00Z",
            "source": {"source_id": "s_future", "source_type": "peer_review"},
            "ranking": {"score": 0.95},
        }
    ]
    ledger = adjudicate_claim_ledger(
        hypothesis_id="h_time",
        claims=["Treatment improves outcomes"],
        evidence_items=items,
        hypothesis_evidence_ids=["future_src"],
        as_of_utc="2026-12-20T00:00:00Z",
    )
    assert ledger[0]["excluded_future_evidence_ids"] == ["future_src"]
    assert ledger[0]["independent_support_families"] == 0
    assert ledger[0]["verdict"] == "unresolved"


def test_zero_independent_evidence_keeps_calibrated_probability_null() -> None:
    """Under zero independent evidence, calibrated truth probability must be None, never 0.5/0.8."""
    fixture = {
        "fixture_id": "zero_evidence_case",
        "description": "Zero relevant evidence must not fabricate calibrated probability.",
        "evidence": [
            {
                "evidence_id": "e_none",
                "rank": 4,
                "title": "Unrelated note",
                "snippet": "Unrelated weather observation.",
                "source": {"source_id": "s_none", "source_type": "web"},
                "ranking": {"score": 0.1},
            }
        ],
        "hypotheses": [
            {
                "hypothesis_id": "h_zero",
                "claim_text": "Catalyst accelerates reaction rate",
                "evidence_ids": ["e_none"],
            }
        ],
        "expected": {
            "selected_hypothesis_id": "h_zero",
            "selected_verdict_classes": ["unresolved"],
            "confidence_range": [0.0, 0.45],
            "contradiction_severity": ["none"],
            "coverage_max": 0.34,
        },
    }
    evaluated = _evaluate_fixture(fixture)
    selected = evaluated["selected"]
    assert selected["calibrated_probability"] is None
    assert selected["adjudication"]["calibrated_truth_probability"] is None
    assert selected["claim_ledger"][0]["calibrated_truth_probability"] is None
    summary = summarize_hypothesis_adjudication(selected["claim_ledger"])
    assert summary["calibrated_truth_probability"] is None


def test_cross_domain_synthesis_derives_domains_from_actual_receipts() -> None:
    """_cross_domain_synthesis must not fabricate domains_used when no supporting signals contributed."""
    empty_claim = {
        "support_evidence_ids": [],
        "contradicting_evidence_ids": [],
        "coverage_score": 0.0,
        "contradiction_severity": "none",
        "evidence_balance": 0.0,
    }
    synthesis = _cross_domain_synthesis(empty_claim)
    assert synthesis["evidence_domains_used"] == []

    causal_claim = {
        "support_evidence_ids": ["e1"],
        "contradicting_evidence_ids": [],
        "coverage_score": 0.7,
        "contradiction_severity": "none",
        "evidence_balance": 0.9,
        "causal_signal_present": True,
        "benchmark_signal_present": False,
        "graph_signal_present": False,
    }
    synthesis2 = _cross_domain_synthesis(causal_claim)
    assert "causal_lane_output" in synthesis2["evidence_domains_used"]
    assert "retrieval_evidence" in synthesis2["evidence_domains_used"]
    assert "adversarial_objections" not in synthesis2["evidence_domains_used"]
    assert "graph_provenance_connections" not in synthesis2["evidence_domains_used"]
