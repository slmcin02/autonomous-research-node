from __future__ import annotations

import re
from typing import Any

from services.orchestrator.adjudication import adjudicate_claim_ledger, summarize_hypothesis_adjudication

GAP_PRIORITIES = {
    "major_contradiction_low_support": 100,
    "unresolved_claim": 90,
    "missing_evidence": 80,
    "low_coverage": 70,
    "mixed_claim_needs_disambiguation": 60,
}
CONFIDENCE_EPSILON = 0.01
COVERAGE_EPSILON = 0.01


def detect_evidence_gaps(hypotheses: list[dict[str, Any]], *, max_gaps: int = 8) -> list[dict[str, Any]]:
    gaps: list[dict[str, Any]] = []
    for hypothesis in hypotheses:
        hypothesis_id = str(hypothesis.get("hypothesis_id", ""))
        claim_ledger = list(hypothesis.get("claim_ledger", []))
        for idx, claim in enumerate(claim_ledger, start=1):
            claim_id = str(claim.get("claim_id", f"{hypothesis_id}-claim-{idx}"))
            claim_text = str(claim.get("claim_text", "")).strip() or f"claim {idx}"
            coverage = float(claim.get("coverage_score", 0.0))
            support = float(claim.get("source_weighted_support", 0.0))
            contradiction = float(claim.get("source_weighted_contradiction", 0.0))
            contradiction_severity = str(claim.get("contradiction_severity", "none"))
            verdict = str(claim.get("verdict", "unresolved"))
            supporting = list(claim.get("support_evidence_ids", []))
            contradicting = list(claim.get("contradicting_evidence_ids", []))

            if not supporting and not contradicting:
                gaps.append(
                    _gap_record(
                        hypothesis_id=hypothesis_id,
                        claim_id=claim_id,
                        gap_type="missing_evidence",
                        description=f"No direct support/contradiction evidence mapped for: {claim_text}",
                        claim_text=claim_text,
                    )
                )
            if verdict == "unresolved":
                gaps.append(
                    _gap_record(
                        hypothesis_id=hypothesis_id,
                        claim_id=claim_id,
                        gap_type="unresolved_claim",
                        description=f"Claim remains unresolved after first-pass adjudication: {claim_text}",
                        claim_text=claim_text,
                    )
                )
            if contradiction_severity == "major" and support <= contradiction:
                gaps.append(
                    _gap_record(
                        hypothesis_id=hypothesis_id,
                        claim_id=claim_id,
                        gap_type="major_contradiction_low_support",
                        description=f"Major contradiction pressure with insufficient support: {claim_text}",
                        claim_text=claim_text,
                    )
                )
            if coverage < 0.4:
                gaps.append(
                    _gap_record(
                        hypothesis_id=hypothesis_id,
                        claim_id=claim_id,
                        gap_type="low_coverage",
                        description=f"Coverage score below threshold ({coverage:.2f}) for: {claim_text}",
                        claim_text=claim_text,
                    )
                )
            if verdict == "mixed":
                gaps.append(
                    _gap_record(
                        hypothesis_id=hypothesis_id,
                        claim_id=claim_id,
                        gap_type="mixed_claim_needs_disambiguation",
                        description=f"Mixed verdict requires disambiguation for: {claim_text}",
                        claim_text=claim_text,
                    )
                )

    ranked = sorted(
        _dedupe_gaps(gaps),
        key=lambda gap: (-int(gap["priority"]), gap["hypothesis_id"], gap["claim_id"], gap["gap_type"]),
    )
    for position, gap in enumerate(ranked[:max_gaps], start=1):
        gap["gap_rank"] = position
    return ranked[:max_gaps]


def apply_adaptive_readjudication(
    *,
    hypotheses: list[dict[str, Any]],
    evidence_items: list[dict[str, Any]],
    claim_to_new_evidence: dict[str, list[str]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    evidence_by_id = {item.get("evidence_id"): item for item in evidence_items if item.get("evidence_id")}
    deltas: list[dict[str, Any]] = []

    for hypothesis in hypotheses:
        hypothesis_id = str(hypothesis.get("hypothesis_id", ""))
        before_ledger = list(hypothesis.get("claim_ledger", []))
        if not before_ledger:
            continue
        claim_texts = [str(claim.get("claim_text", "")).strip() for claim in before_ledger]
        evidence_ids = list(hypothesis.get("evidence_ids", []))
        for claim in before_ledger:
            for evidence_id in claim_to_new_evidence.get(str(claim.get("claim_id", "")), []):
                if evidence_id in evidence_by_id and evidence_id not in evidence_ids:
                    evidence_ids.append(evidence_id)
        updated_ledger = adjudicate_claim_ledger(
            hypothesis_id=hypothesis_id,
            claims=claim_texts,
            evidence_items=evidence_items,
            hypothesis_evidence_ids=evidence_ids,
        )
        updated_adjudication = summarize_hypothesis_adjudication(updated_ledger)
        before_by_claim = {row.get("claim_id"): row for row in before_ledger}

        claim_deltas = []
        meaningful_change = False
        for row in updated_ledger:
            claim_id = str(row.get("claim_id", ""))
            before = before_by_claim.get(claim_id, {})
            delta = _claim_delta(before=before, after=row)
            if delta["change_type"] != "no_material_change":
                meaningful_change = True
            claim_deltas.append(delta)

        hypothesis["evidence_ids"] = evidence_ids
        hypothesis["claim_ledger"] = updated_ledger
        hypothesis["hypothesis_adjudication"] = updated_adjudication
        hypothesis["adaptive_readjudication"] = {
            "applied": True,
            "claims_changed": sum(1 for row in claim_deltas if row["change_type"] != "no_material_change"),
        }
        hypothesis["final_support_score"] = round(
            max(0.0, min(0.99, float(hypothesis.get("final_support_score", 0.0)) + 0.02 * updated_adjudication["evidence_balance"])),
            4,
        )
        hypothesis["final_confidence"] = round(
            max(
                0.0,
                min(
                    0.99,
                    float(hypothesis.get("final_confidence", 0.0))
                    + 0.03 * updated_adjudication["coverage_score"]
                    - 0.03 * updated_adjudication["source_weighted_contradiction"],
                ),
            ),
            4,
        )
        hypothesis["final_contradiction_flag"] = updated_adjudication["contradiction_severity"] in {"moderate", "major"}

        deltas.append(
            {
                "hypothesis_id": hypothesis_id,
                "before_adjudication": summarize_hypothesis_adjudication(before_ledger),
                "after_adjudication": updated_adjudication,
                "claim_deltas": claim_deltas,
                "had_meaningful_change": meaningful_change,
            }
        )
    return hypotheses, deltas


def build_adaptive_summary(
    *,
    gaps: list[dict[str, Any]],
    followup_results: list[dict[str, Any]],
    challenger_results: list[dict[str, Any]],
    readjudication_deltas: list[dict[str, Any]],
    evidence_items: list[dict[str, Any]],
) -> dict[str, Any]:
    verdict_flips = 0
    confidence_changes = 0
    claims_changed = 0
    unresolved_resolved = 0
    for row in readjudication_deltas:
        for claim_delta in row.get("claim_deltas", []):
            if claim_delta.get("before", {}).get("verdict") != claim_delta.get("after", {}).get("verdict"):
                verdict_flips += 1
            if abs(float(claim_delta.get("confidence_delta_proxy", 0.0))) > 0.001:
                confidence_changes += 1
            if claim_delta.get("change_type") != "no_material_change":
                claims_changed += 1
            if claim_delta.get("change_type") == "resolved_unresolved_claim":
                unresolved_resolved += 1

    stage_weight = {"followup": "source_weighted_support", "challenger": "source_weighted_contradiction"}
    strongest: dict[str, tuple[str, float]] = {"followup": ("", -1.0), "challenger": ("", -1.0)}
    for item in evidence_items:
        prov = item.get("adaptive_provenance", {})
        stage = prov.get("stage")
        if stage not in strongest:
            continue
        score = float(item.get("ranking", {}).get("score", 0.0))
        if score > strongest[stage][1]:
            strongest[stage] = (str(item.get("evidence_id", "")), score)

    return {
        "total_gaps_detected": len(gaps),
        "followup_queries_run": len(followup_results),
        "challenger_queries_run": len(challenger_results),
        "claims_changed_after_followup": claims_changed,
        "verdict_flips_after_followup": verdict_flips,
        "confidence_changes_after_followup": confidence_changes,
        "unresolved_claims_resolved": unresolved_resolved,
        "strongest_newly_added_supporting_evidence": strongest["followup"][0] or None,
        "strongest_newly_added_contradicting_evidence": strongest["challenger"][0] or None,
        "stage_weight_keys": stage_weight,
    }


def snapshot_reasoning_state(hypotheses: list[dict[str, Any]]) -> dict[str, Any]:
    verdict_counts = {verdict: 0 for verdict in ("supported", "mixed", "unresolved", "unsupported")}
    contradiction_profile = {"none": 0, "minor": 0, "moderate": 0, "major": 0}
    coverage_values: list[float] = []
    confidence_values: list[float] = []
    ranking_rows: list[tuple[str, float, float]] = []

    for hypothesis in hypotheses:
        hypothesis_id = str(hypothesis.get("hypothesis_id", ""))
        confidence = float(hypothesis.get("final_confidence", hypothesis.get("confidence", 0.0)))
        support = float(hypothesis.get("final_support_score", hypothesis.get("support_score", 0.0)))
        confidence_values.append(confidence)
        ranking_rows.append((hypothesis_id, confidence, support))
        for claim in hypothesis.get("claim_ledger", []):
            verdict = str(claim.get("verdict", "unresolved"))
            if verdict in verdict_counts:
                verdict_counts[verdict] += 1
            contradiction = str(claim.get("contradiction_severity", "none"))
            contradiction_profile[contradiction] = contradiction_profile.get(contradiction, 0) + 1
            coverage_values.append(float(claim.get("coverage_score", 0.0)))

    ranking_signature = [row[0] for row in sorted(ranking_rows, key=lambda row: (-row[1], -row[2], row[0]))]
    avg_confidence = sum(confidence_values) / len(confidence_values) if confidence_values else 0.0
    avg_coverage = sum(coverage_values) / len(coverage_values) if coverage_values else 0.0
    return {
        "verdict_counts": verdict_counts,
        "contradiction_profile": contradiction_profile,
        "ranking_signature": ranking_signature,
        "avg_confidence": round(avg_confidence, 4),
        "avg_coverage": round(avg_coverage, 4),
    }


def assess_evidence_novelty(
    *,
    packet: dict[str, Any],
    existing_evidence: list[dict[str, Any]],
    min_novel_score: float = 0.2,
) -> dict[str, Any]:
    evidence_id = str(packet.get("evidence_id", ""))
    if not evidence_id:
        return {"label": "low_impact_evidence", "is_novel": False, "matched_evidence_id": None, "lexical_similarity": 0.0}

    for item in existing_evidence:
        if evidence_id == str(item.get("evidence_id", "")):
            return {
                "label": "duplicate_evidence",
                "is_novel": False,
                "matched_evidence_id": evidence_id,
                "lexical_similarity": 1.0,
            }

    candidate_text = " ".join(
        str(packet.get(field, "")).strip()
        for field in ("title", "snippet", "chunk_summary")
        if str(packet.get(field, "")).strip()
    )
    best_similarity = 0.0
    best_match_id: str | None = None
    candidate_tokens = _tokenize(candidate_text)
    for item in existing_evidence:
        existing_text = " ".join(
            str(item.get(field, "")).strip()
            for field in ("title", "snippet", "chunk_summary")
            if str(item.get(field, "")).strip()
        )
        similarity = _jaccard(candidate_tokens, _tokenize(existing_text))
        if similarity > best_similarity:
            best_similarity = similarity
            best_match_id = str(item.get("evidence_id", ""))

    score = float(packet.get("ranking", {}).get("score", 0.0))
    if best_similarity >= 0.8:
        return {
            "label": "lexical_near_duplicate_noise",
            "is_novel": False,
            "matched_evidence_id": best_match_id,
            "lexical_similarity": round(best_similarity, 4),
        }
    if score < min_novel_score:
        return {
            "label": "low_impact_evidence",
            "is_novel": False,
            "matched_evidence_id": best_match_id,
            "lexical_similarity": round(best_similarity, 4),
        }
    return {
        "label": "truly_new_evidence",
        "is_novel": True,
        "matched_evidence_id": best_match_id,
        "lexical_similarity": round(best_similarity, 4),
    }


def evaluate_stop_criteria(
    *,
    round_index: int,
    max_rounds: int,
    retrieval_budget_remaining: int,
    round_delta: dict[str, Any],
) -> dict[str, Any]:
    fired: list[str] = []
    if round_delta.get("new_evidence_count", 0) == 0:
        fired.append("no_meaningful_new_evidence_added")
    if round_delta.get("verdict_flips", 0) == 0:
        fired.append("no_meaningful_claim_verdict_changes")
    if abs(float(round_delta.get("avg_confidence_delta", 0.0))) < CONFIDENCE_EPSILON:
        fired.append("no_meaningful_confidence_change")
    if float(round_delta.get("avg_coverage_delta", 0.0)) < COVERAGE_EPSILON:
        fired.append("no_meaningful_coverage_improvement")
    if round_delta.get("ranking_stable", False):
        fired.append("hypothesis_ranking_stabilized")
    if round_delta.get("contradiction_profile_stable", False):
        fired.append("contradiction_profile_stabilized")
    if retrieval_budget_remaining <= 0:
        fired.append("retrieval_budget_exhausted")
    if round_index >= max_rounds:
        fired.append("round_limit_reached")

    convergence_rules = {
        "no_meaningful_new_evidence_added",
        "no_meaningful_claim_verdict_changes",
        "no_meaningful_confidence_change",
        "no_meaningful_coverage_improvement",
        "hypothesis_ranking_stabilized",
        "contradiction_profile_stabilized",
    }
    fired_convergence = [rule for rule in fired if rule in convergence_rules]
    should_stop = "retrieval_budget_exhausted" in fired or "round_limit_reached" in fired
    if not should_stop and round_index >= 2 and len(fired_convergence) >= 4:
        should_stop = True

    return {"should_stop": should_stop, "stop_rules_fired": fired}


def build_round_delta(
    *,
    before_snapshot: dict[str, Any],
    after_snapshot: dict[str, Any],
    readjudication_deltas: list[dict[str, Any]],
    new_evidence_count: int,
    novel_evidence_count: int,
    novelty_breakdown: dict[str, int],
    gaps_detected: int,
    followup_queries_run: int,
    challenger_queries_run: int,
) -> dict[str, Any]:
    verdict_flips = 0
    for row in readjudication_deltas:
        for claim_delta in row.get("claim_deltas", []):
            if claim_delta.get("before", {}).get("verdict") != claim_delta.get("after", {}).get("verdict"):
                verdict_flips += 1
    return {
        "gaps_detected": gaps_detected,
        "followup_queries_run": followup_queries_run,
        "challenger_queries_run": challenger_queries_run,
        "new_evidence_count": int(new_evidence_count),
        "novel_evidence_count": int(novel_evidence_count),
        "novelty_breakdown": novelty_breakdown,
        "verdict_flips": verdict_flips,
        "avg_confidence_delta": round(
            float(after_snapshot.get("avg_confidence", 0.0)) - float(before_snapshot.get("avg_confidence", 0.0)), 4
        ),
        "avg_coverage_delta": round(
            float(after_snapshot.get("avg_coverage", 0.0)) - float(before_snapshot.get("avg_coverage", 0.0)), 4
        ),
        "ranking_stable": before_snapshot.get("ranking_signature") == after_snapshot.get("ranking_signature"),
        "contradiction_profile_stable": before_snapshot.get("contradiction_profile") == after_snapshot.get("contradiction_profile"),
    }


def _claim_delta(*, before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    before_verdict = str(before.get("verdict", "unresolved"))
    after_verdict = str(after.get("verdict", "unresolved"))
    support_delta = round(float(after.get("source_weighted_support", 0.0)) - float(before.get("source_weighted_support", 0.0)), 4)
    contradiction_delta = round(
        float(after.get("source_weighted_contradiction", 0.0)) - float(before.get("source_weighted_contradiction", 0.0)),
        4,
    )
    coverage_delta = round(float(after.get("coverage_score", 0.0)) - float(before.get("coverage_score", 0.0)), 4)
    balance_delta = round(float(after.get("evidence_balance", 0.0)) - float(before.get("evidence_balance", 0.0)), 4)
    if before_verdict == "unresolved" and after_verdict != "unresolved":
        change_type = "resolved_unresolved_claim"
    elif support_delta > 0.05 and contradiction_delta <= 0:
        change_type = "strengthened_support"
    elif contradiction_delta > 0.05:
        change_type = "increased_contradiction"
    elif before_verdict != after_verdict or abs(balance_delta) > 0.1 or abs(coverage_delta) > 0.1:
        change_type = "meaningful_change"
    else:
        change_type = "no_material_change"
    return {
        "claim_id": after.get("claim_id"),
        "before": {
            "verdict": before_verdict,
            "confidence": before.get("confidence_explanation"),
            "contradiction_severity": before.get("contradiction_severity"),
            "coverage_score": before.get("coverage_score"),
            "evidence_balance": before.get("evidence_balance"),
        },
        "after": {
            "verdict": after_verdict,
            "confidence": after.get("confidence_explanation"),
            "contradiction_severity": after.get("contradiction_severity"),
            "coverage_score": after.get("coverage_score"),
            "evidence_balance": after.get("evidence_balance"),
        },
        "confidence_delta_proxy": balance_delta,
        "coverage_delta": coverage_delta,
        "contradiction_delta": contradiction_delta,
        "support_delta": support_delta,
        "change_type": change_type,
    }


def _gap_record(
    *,
    hypothesis_id: str,
    claim_id: str,
    gap_type: str,
    description: str,
    claim_text: str,
) -> dict[str, Any]:
    priority = GAP_PRIORITIES.get(gap_type, 50)
    gap_id = f"gap:{hypothesis_id}:{claim_id}:{gap_type}"
    return {
        "gap_id": gap_id,
        "hypothesis_id": hypothesis_id,
        "claim_id": claim_id,
        "gap_type": gap_type,
        "description": description,
        "priority": priority,
        "suggested_followup_query": f"{claim_text} independent evidence {gap_type.replace('_', ' ')}",
        "suggested_challenger_query": f"{claim_text} contrary evidence alternative explanation",
    }


def _dedupe_gaps(gaps: list[dict[str, Any]]) -> list[dict[str, Any]]:
    deduped: dict[str, dict[str, Any]] = {}
    for row in gaps:
        deduped[row["gap_id"]] = row
    return list(deduped.values())


def _tokenize(text: str) -> set[str]:
    return {token for token in re.findall(r"[a-z0-9]+", text.lower()) if len(token) > 2}


def _jaccard(left: set[str], right: set[str]) -> float:
    if not left and not right:
        return 1.0
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)
