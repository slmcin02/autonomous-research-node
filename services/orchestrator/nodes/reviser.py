from __future__ import annotations

from typing import Any

from services.orchestrator.adjudication import adjudicate_claim_ledger, summarize_hypothesis_adjudication
from services.orchestrator.policies.confidence import apply_confidence_sanity
from services.orchestrator.state import RunState


def _clamp(value: float, lower: float = 0.0, upper: float = 0.99) -> float:
    return max(lower, min(upper, value))



def run(state: RunState) -> RunState:
    critique_by_hypothesis = {
        item.get("hypothesis_id"): item
        for item in state.critique_output.get("per_hypothesis_critique", [])
        if isinstance(item, dict) and item.get("hypothesis_id")
    }
    synthesis_by_hypothesis = {
        item.get("hypothesis_id"): item
        for item in state.synthesis_output.get("per_hypothesis_synthesis", [])
        if isinstance(item, dict) and item.get("hypothesis_id")
    }

    revision_rows: list[dict[str, Any]] = []
    quality_rows: list[dict[str, Any]] = []
    evidence_items = list(state.evidence_package.get("evidence", []))

    for hypothesis in state.hypotheses:
        hypothesis_id = hypothesis["hypothesis_id"]
        critique_v1 = critique_by_hypothesis.get(hypothesis_id, {})
        synthesis_v1 = synthesis_by_hypothesis.get(hypothesis_id, {})

        weaknesses = list(critique_v1.get("weaknesses", []))
        missing_evidence = list(critique_v1.get("missing_evidence", []))
        contradictions = list(critique_v1.get("contradictions", []))
        recommendations = list(critique_v1.get("revision_recommendations", []))
        unresolved_before = len(weaknesses) + len(missing_evidence) + len(contradictions)

        evidence_ids = list(hypothesis.get("evidence_ids", []))
        addressed_limit = 2 if len(evidence_ids) >= 3 else 1 if len(evidence_ids) >= 2 else 0
        unresolved_after = max(0, unresolved_before - addressed_limit)

        addressed_recommendations = recommendations[:addressed_limit]
        revision_notes = [f"Addressed recommendation: {note}" for note in addressed_recommendations]
        revision_notes.extend(f"Remaining gap: {gap}" for gap in missing_evidence[addressed_limit:])

        base_support = float(hypothesis.get("support_score", 0.0))
        base_confidence = float(hypothesis.get("confidence", 0.0))
        contradiction_v1 = bool(hypothesis.get("contradiction_flag", False))
        critique_penalty = min(0.3, unresolved_after * 0.05 + (0.08 if contradiction_v1 else 0.0))
        revision_bonus = 0.06 if unresolved_after < unresolved_before else 0.0

        final_support_score = round(_clamp(base_support - critique_penalty + revision_bonus), 4)
        final_confidence = round(_clamp(base_confidence - (unresolved_after * 0.025) + revision_bonus), 4)
        final_contradiction_flag = contradiction_v1 and unresolved_after > 0
        revision_improved_confidence = final_confidence > base_confidence
        revision_remaining_gaps = missing_evidence[addressed_limit:] + contradictions
        revision_applied = bool(revision_notes) or unresolved_before > 0

        revised_claims = [f"Revision for {hypothesis_id}: {claim}" for claim in synthesis_v1.get("claims", [])]
        if not revised_claims:
            revised_claims = [f"Revision for {hypothesis_id}: evidence remains partial but directionally informative."]

        claim_ledger = adjudicate_claim_ledger(
            hypothesis_id=hypothesis_id,
            claims=revised_claims,
            evidence_items=evidence_items,
            hypothesis_evidence_ids=evidence_ids,
        )
        adjudication = summarize_hypothesis_adjudication(claim_ledger)

        final_support_score = round(_clamp(final_support_score + 0.04 * adjudication["evidence_balance"]), 4)
        final_confidence = round(
            _clamp(
                final_confidence
                + 0.03 * adjudication["coverage_score"]
                - 0.03 * adjudication["source_weighted_contradiction"]
            ),
            4,
        )
        final_contradiction_flag = adjudication["contradiction_severity"] in {"moderate", "major"} or final_contradiction_flag

        confidence_sanity = apply_confidence_sanity(
            confidence=final_confidence,
            hypothesis_verdict=adjudication["verdict"],
            contradiction_severity=adjudication["contradiction_severity"],
            coverage_score=float(adjudication["coverage_score"]),
            claim_ledger=claim_ledger,
        )
        final_confidence = float(confidence_sanity["adjusted_confidence"])

        if adjudication["verdict"] == "supported" and final_support_score >= 0.6 and not final_contradiction_flag:
            final_status = "supported"
        elif adjudication["verdict"] == "unsupported":
            final_status = "unsupported"
        elif final_support_score >= 0.4:
            final_status = "mixed"
        else:
            final_status = "unsupported"

        synthesis_v2 = {
            "hypothesis_id": hypothesis_id,
            "statement": hypothesis.get("statement"),
            "revised_claims": revised_claims,
            "addressed_critique": addressed_recommendations,
            "remaining_gaps": revision_remaining_gaps,
            "confidence": final_confidence,
            "claim_ledger": claim_ledger,
            "adjudication": adjudication,
        }

        quality_signals = {
            "unresolved_issues_v1": unresolved_before,
            "unresolved_issues_v2": unresolved_after,
            "unresolved_issues_reduced": unresolved_after < unresolved_before,
            "contradiction_flag_v1": contradiction_v1,
            "contradiction_flag_v2": final_contradiction_flag,
            "confidence_delta": round(final_confidence - base_confidence, 4),
            "coverage_gap_improved": hypothesis.get("coverage_gap") != "low" and unresolved_after < unresolved_before,
            "adjudication_verdict": adjudication["verdict"],
            "adjudication_evidence_balance": adjudication["evidence_balance"],
            "adjudication_contradiction_severity": adjudication["contradiction_severity"],
            "confidence_sanity": confidence_sanity,
        }

        hypothesis.update(
            {
                "synthesis_v2": synthesis_v2,
                "revision_notes": revision_notes,
                "revision_applied": revision_applied,
                "revision_improved_confidence": revision_improved_confidence,
                "revision_remaining_gaps": revision_remaining_gaps,
                "final_support_score": final_support_score,
                "final_confidence": final_confidence,
                "final_contradiction_flag": final_contradiction_flag,
                "status": final_status,
                "revision_quality_signals": quality_signals,
                "claim_ledger": claim_ledger,
                "hypothesis_adjudication": adjudication,
            }
        )

        revision_rows.append(
            {
                "hypothesis_id": hypothesis_id,
                "revision_applied": revision_applied,
                "revision_notes": revision_notes,
                "synthesis_v2": synthesis_v2,
                "final_support_score": final_support_score,
                "final_confidence": final_confidence,
                "final_contradiction_flag": final_contradiction_flag,
                "claim_ledger": claim_ledger,
                "adjudication": adjudication,
            }
        )
        quality_rows.append({"hypothesis_id": hypothesis_id, **quality_signals})

    state.synthesis_output["revision_stage"] = {
        "enabled": True,
        "per_hypothesis_revision": revision_rows,
    }
    state.synthesis_output["revision_quality_signals"] = quality_rows
    state.critique_output["revision_rescoring"] = [
        {
            "hypothesis_id": row["hypothesis_id"],
            "revision_applied": row["revision_applied"],
            "final_support_score": row["final_support_score"],
            "final_confidence": row["final_confidence"],
            "final_contradiction_flag": row["final_contradiction_flag"],
            "adjudication": row["adjudication"],
        }
        for row in revision_rows
    ]

    state.node_progress.append("reviser")
    return state
