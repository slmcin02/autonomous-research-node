from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

NEGATION_MARKERS = (" no ", " not ", " never ", " null ", " contradictory ", " contradict ", " failed ")
SOURCE_TYPE_WEIGHTS = {
    "peer_review": 1.2,
    "journal": 1.15,
    "report": 1.0,
    "web": 0.9,
    "doc": 0.9,
    "fallback_seed": 0.8,
}


@dataclass
class EvidenceClassification:
    evidence_id: str
    label: str
    weighted_score: float


def _tokenize(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def source_weight(evidence_item: dict[str, Any], *, contradictory: bool = False) -> float:
    source = evidence_item.get("source", {}) if isinstance(evidence_item, dict) else {}
    source_type = str(source.get("source_type", "doc"))
    source_type_weight = SOURCE_TYPE_WEIGHTS.get(source_type, 0.85)
    retrieval_score = float(evidence_item.get("ranking", {}).get("score", 0.0))
    rank = int(evidence_item.get("rank", 99) or 99)

    retrieval_factor = 0.5 + min(max(retrieval_score, 0.0), 1.0)
    rank_factor = 1.0 / (1.0 + 0.14 * max(rank - 1, 0))
    contradiction_factor = 1.05 if contradictory else 1.0
    return round(source_type_weight * retrieval_factor * rank_factor * contradiction_factor, 4)


def classify_evidence_for_claim(
    claim_text: str,
    evidence_item: dict[str, Any],
    *,
    hypothesis_evidence_ids: set[str],
) -> EvidenceClassification:
    evidence_id = str(evidence_item.get("evidence_id", ""))
    retrieval_score = float(evidence_item.get("ranking", {}).get("score", 0.0))
    rank = int(evidence_item.get("rank", 99) or 99)
    evidence_text = f"{evidence_item.get('title', '')} {evidence_item.get('snippet', '')}".lower()

    claim_tokens = _tokenize(claim_text)
    evidence_tokens = _tokenize(evidence_text)
    overlap = len(claim_tokens & evidence_tokens)
    overlap_ratio = overlap / max(len(claim_tokens), 1)

    is_negating = any(marker in f" {evidence_text} " for marker in NEGATION_MARKERS)
    hypothesis_linked = evidence_id in hypothesis_evidence_ids

    if (retrieval_score < 0.26 and rank >= 3) or (is_negating and overlap_ratio >= 0.1):
        label = "contradicting"
    elif hypothesis_linked and (retrieval_score >= 0.5 or overlap_ratio >= 0.18):
        label = "supporting"
    elif overlap_ratio >= 0.08 or retrieval_score >= 0.34:
        label = "neutral"
    else:
        label = "neutral"

    weighted_score = source_weight(evidence_item, contradictory=(label == "contradicting"))
    return EvidenceClassification(evidence_id=evidence_id, label=label, weighted_score=weighted_score)


def adjudicate_claim_ledger(
    *,
    hypothesis_id: str,
    claims: list[str],
    evidence_items: list[dict[str, Any]],
    hypothesis_evidence_ids: list[str],
) -> list[dict[str, Any]]:
    indexed_evidence = {
        item.get("evidence_id"): item for item in evidence_items if isinstance(item, dict) and item.get("evidence_id")
    }
    unique_hyp_ids = list(dict.fromkeys(hypothesis_evidence_ids))
    hypothesis_evidence_set = set(unique_hyp_ids)

    ledger: list[dict[str, Any]] = []
    for claim_rank, claim_text in enumerate(claims, start=1):
        support_ids: list[str] = []
        contradict_ids: list[str] = []
        neutral_ids: list[str] = []
        weighted_support = 0.0
        weighted_contradiction = 0.0

        for evidence_id in unique_hyp_ids:
            item = indexed_evidence.get(evidence_id)
            if not item:
                continue
            classified = classify_evidence_for_claim(
                claim_text,
                item,
                hypothesis_evidence_ids=hypothesis_evidence_set,
            )
            if classified.label == "supporting":
                support_ids.append(evidence_id)
                weighted_support += classified.weighted_score
            elif classified.label == "contradicting":
                contradict_ids.append(evidence_id)
                weighted_contradiction += classified.weighted_score
            else:
                neutral_ids.append(evidence_id)

        coverage_observed = len(set(support_ids + contradict_ids))
        coverage_score = round(min(1.0, coverage_observed / max(min(len(unique_hyp_ids), 3), 1)), 4)
        evidence_balance = round(weighted_support - weighted_contradiction, 4)

        if weighted_contradiction >= 0.75 and weighted_contradiction >= weighted_support:
            contradiction_severity = "major"
        elif weighted_contradiction >= 0.3:
            contradiction_severity = "moderate"
        elif weighted_contradiction > 0:
            contradiction_severity = "minor"
        else:
            contradiction_severity = "none"

        if weighted_support >= 0.85 and weighted_contradiction <= 0.25 and coverage_score >= 0.5:
            verdict = "supported"
        elif weighted_contradiction >= 0.6 and weighted_support < 0.45:
            verdict = "unsupported"
        elif coverage_score < 0.34 and weighted_support < 0.5:
            verdict = "unresolved"
        elif weighted_support > 0.35 and weighted_contradiction > 0.2:
            verdict = "mixed"
        elif weighted_support >= 0.55:
            verdict = "supported"
        else:
            verdict = "unresolved"

        confidence_explanation = (
            f"support={weighted_support:.3f}, contradiction={weighted_contradiction:.3f}, "
            f"coverage={coverage_score:.2f}, severity={contradiction_severity}"
        )
        ledger.append(
            {
                "claim_id": f"{hypothesis_id}-claim-{claim_rank}",
                "hypothesis_id": hypothesis_id,
                "claim_text": claim_text,
                "support_evidence_ids": support_ids,
                "contradicting_evidence_ids": contradict_ids,
                "neutral_evidence_ids": neutral_ids,
                "source_weighted_support": round(weighted_support, 4),
                "source_weighted_contradiction": round(weighted_contradiction, 4),
                "evidence_balance": evidence_balance,
                "coverage_score": coverage_score,
                "contradiction_severity": contradiction_severity,
                "verdict": verdict,
                "confidence_explanation": confidence_explanation,
            }
        )
    return ledger


def summarize_hypothesis_adjudication(claim_ledger: list[dict[str, Any]]) -> dict[str, Any]:
    verdict_counts = {"supported": 0, "mixed": 0, "unresolved": 0, "unsupported": 0}
    support = 0.0
    contradiction = 0.0
    coverage = 0.0
    for claim in claim_ledger:
        verdict = claim.get("verdict")
        if verdict in verdict_counts:
            verdict_counts[verdict] += 1
        support += float(claim.get("source_weighted_support", 0.0))
        contradiction += float(claim.get("source_weighted_contradiction", 0.0))
        coverage += float(claim.get("coverage_score", 0.0))

    claim_count = max(len(claim_ledger), 1)
    net_balance = round(support - contradiction, 4)
    avg_coverage = round(coverage / claim_count, 4)
    if contradiction >= support and contradiction > 0.4:
        contradiction_severity = "major"
    elif contradiction > 0.2:
        contradiction_severity = "moderate"
    elif contradiction > 0:
        contradiction_severity = "minor"
    else:
        contradiction_severity = "none"

    if verdict_counts["supported"] == len(claim_ledger) and len(claim_ledger) > 0:
        verdict = "supported"
    elif verdict_counts["unsupported"] >= max(1, len(claim_ledger) // 2):
        verdict = "unsupported"
    elif verdict_counts["mixed"] > 0:
        verdict = "mixed"
    elif verdict_counts["unresolved"] > 0:
        verdict = "unresolved"
    else:
        verdict = "unresolved"

    return {
        "claims_total": len(claim_ledger),
        "verdict_counts": verdict_counts,
        "source_weighted_support": round(support, 4),
        "source_weighted_contradiction": round(contradiction, 4),
        "evidence_balance": net_balance,
        "coverage_score": avg_coverage,
        "contradiction_severity": contradiction_severity,
        "verdict": verdict,
    }


def build_epistemic_scorecard(
    *,
    selected_hypothesis_id: str | None,
    selected_claim_ledger: list[dict[str, Any]],
) -> dict[str, Any]:
    verdict_counts = {"supported": 0, "mixed": 0, "unresolved": 0, "unsupported": 0}
    strongest_support: list[tuple[str, float]] = []
    strongest_contradiction: list[tuple[str, float]] = []

    for claim in selected_claim_ledger:
        verdict = claim.get("verdict")
        if verdict in verdict_counts:
            verdict_counts[verdict] += 1

        support_weight = float(claim.get("source_weighted_support", 0.0))
        contradiction_weight = float(claim.get("source_weighted_contradiction", 0.0))
        for evidence_id in claim.get("support_evidence_ids", []):
            strongest_support.append((str(evidence_id), support_weight))
        for evidence_id in claim.get("contradicting_evidence_ids", []):
            strongest_contradiction.append((str(evidence_id), contradiction_weight))

    strongest_supporting_evidence_ids = [
        evidence_id for evidence_id, _ in sorted(strongest_support, key=lambda item: (-item[1], item[0]))[:5]
    ]
    strongest_contradicting_evidence_ids = [
        evidence_id for evidence_id, _ in sorted(strongest_contradiction, key=lambda item: (-item[1], item[0]))[:5]
    ]

    if verdict_counts["supported"] and not verdict_counts["unsupported"]:
        rationale = "Most selected claims are supported with limited contradiction pressure."
    elif verdict_counts["unsupported"]:
        rationale = "At least one selected claim is unsupported under current evidence balance."
    elif verdict_counts["mixed"]:
        rationale = "Selected claims contain both support and contradiction, requiring cautious confidence."
    else:
        rationale = "Evidence coverage is limited, so selected claims remain unresolved."

    return {
        "selected_hypothesis_id": selected_hypothesis_id,
        "selected_claim_verdicts": [
            {"claim_id": claim.get("claim_id"), "verdict": claim.get("verdict")} for claim in selected_claim_ledger
        ],
        "total_supported_claims": verdict_counts["supported"],
        "total_mixed_claims": verdict_counts["mixed"],
        "total_unresolved_claims": verdict_counts["unresolved"],
        "total_unsupported_claims": verdict_counts["unsupported"],
        "strongest_supporting_evidence_ids": strongest_supporting_evidence_ids,
        "strongest_contradicting_evidence_ids": strongest_contradicting_evidence_ids,
        "final_confidence_rationale": rationale,
    }
