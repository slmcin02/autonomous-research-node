from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

EXPLICIT_CONTRADICTION_MARKERS = (
    "contradictory",
    "contradicts",
    "contradict",
    "refuted",
    "refutes",
    "disproved",
    "disproves",
    "failed endpoint",
    "no effect",
    "no treatment effect",
    "not confirmed",
)
CASUAL_NEGATION_MARKERS = (" no ", " not ", " never ", " null ", " failed ")
STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "but",
    "by",
    "for",
    "from",
    "has",
    "have",
    "in",
    "is",
    "it",
    "no",
    "not",
    "of",
    "on",
    "or",
    "that",
    "the",
    "there",
    "this",
    "to",
    "under",
    "was",
    "with",
}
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
    entailment_label: str = "UNKNOWN"


def _tokenize(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def _substantive_tokens(text: str) -> set[str]:
    return {tok for tok in _tokenize(text) if tok not in STOPWORDS and len(tok) > 1}


def _parse_utc(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None or dt.utcoffset() is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _lineage_tokens(evidence_item: dict[str, Any]) -> tuple[str, ...]:
    source = evidence_item.get("source", {}) if isinstance(evidence_item, dict) else {}
    if not isinstance(source, dict):
        source = {}
    tokens: list[str] = []
    for field, prefix in (
        ("primary_source_id", "primary"),
        ("copy_of", "primary"),
        ("source_family_id", "family"),
    ):
        val = evidence_item.get(field) or source.get(field)
        if isinstance(val, str) and val.strip():
            tokens.append(f"{prefix}:{val.strip()}")
    if not tokens:
        eid = str(evidence_item.get("evidence_id", "")).strip()
        if eid:
            tokens.append(f"evidence:{eid}")
    return tuple(dict.fromkeys(tokens))


def _resolve_family_roots(items: list[dict[str, Any]]) -> dict[str, str]:
    """Transitively collapse syndicated/copied evidence items into canonical independent families."""
    parent: dict[str, str] = {}

    def find(node: str) -> str:
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    def union(a: str, b: str) -> None:
        parent.setdefault(a, a)
        parent.setdefault(b, b)
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)

    item_anchor: dict[str, str] = {}
    for item in items:
        eid = str(item.get("evidence_id", "")).strip()
        if not eid:
            continue
        tokens = _lineage_tokens(item)
        anchor = tokens[0]
        parent.setdefault(anchor, anchor)
        for tok in tokens[1:]:
            union(anchor, tok)
        item_anchor[eid] = anchor

    return {eid: find(anchor) for eid, anchor in item_anchor.items()}


def source_weight(evidence_item: dict[str, Any], *, contradictory: bool = False) -> float:
    """Compute evidentiary weight strictly from source quality, never search rank or retrieval score."""
    del contradictory
    source = evidence_item.get("source", {}) if isinstance(evidence_item, dict) else {}
    source_type = str(source.get("source_type", "doc")) if isinstance(source, dict) else "doc"
    source_type_weight = SOURCE_TYPE_WEIGHTS.get(source_type, 0.85)
    return round(source_type_weight, 4)


def classify_evidence_for_claim(
    claim_text: str,
    evidence_item: dict[str, Any],
    *,
    hypothesis_evidence_ids: set[str],
) -> EvidenceClassification:
    evidence_id = str(evidence_item.get("evidence_id", ""))
    retrieval_score = float(evidence_item.get("ranking", {}).get("score", 0.0))
    evidence_text = f"{evidence_item.get('title', '')} {evidence_item.get('snippet', '')}".lower()
    inclusion_reason = str(evidence_item.get("inclusion_reason", "")).lower()
    explicit_stance = str(evidence_item.get("stance", "")).strip().upper()

    claim_substantive = _substantive_tokens(claim_text)
    evidence_substantive = _substantive_tokens(evidence_text)
    substantive_overlap = len(claim_substantive & evidence_substantive)
    substantive_ratio = substantive_overlap / max(len(claim_substantive), 1)

    hypothesis_linked = evidence_id in hypothesis_evidence_ids
    has_explicit_contradiction = any(marker in evidence_text for marker in EXPLICIT_CONTRADICTION_MARKERS) or (
        hypothesis_linked and "contradiction" in inclusion_reason
    )
    has_contextual_negation = (
        any(marker in f" {evidence_text} " for marker in CASUAL_NEGATION_MARKERS)
        and substantive_overlap >= 1
        and substantive_ratio >= 0.25
    )

    if explicit_stance in {"REFUTE", "REFUTES", "CONTRADICTING"}:
        label = "contradicting"
        entailment_label = "REFUTES"
    elif explicit_stance in {"SUPPORT", "SUPPORTS", "SUPPORTING"}:
        label = "supporting"
        entailment_label = "SUPPORTS"
    elif explicit_stance in {"IRRELEVANT"}:
        label = "neutral"
        entailment_label = "IRRELEVANT"
    elif explicit_stance in {"MENTION", "MENTIONS"}:
        label = "neutral"
        entailment_label = "MENTIONS"
    elif explicit_stance in {"UNKNOWN"}:
        label = "neutral"
        entailment_label = "UNKNOWN"
    elif has_explicit_contradiction or has_contextual_negation:
        label = "contradicting"
        entailment_label = "REFUTES"
    elif hypothesis_linked and (substantive_ratio >= 0.2 or (retrieval_score >= 0.5 and substantive_overlap >= 1)):
        label = "supporting"
        entailment_label = "SUPPORTS"
    elif substantive_overlap >= 1:
        label = "neutral"
        entailment_label = "MENTIONS"
    else:
        label = "neutral"
        entailment_label = "IRRELEVANT"

    weighted_score = source_weight(evidence_item, contradictory=(label == "contradicting"))
    return EvidenceClassification(
        evidence_id=evidence_id,
        label=label,
        weighted_score=weighted_score,
        entailment_label=entailment_label,
    )


def adjudicate_claim_ledger(
    *,
    hypothesis_id: str,
    claims: list[str],
    evidence_items: list[dict[str, Any]],
    hypothesis_evidence_ids: list[str],
    as_of_utc: str | None = None,
) -> list[dict[str, Any]]:
    indexed_evidence = {
        str(item.get("evidence_id")): item
        for item in evidence_items
        if isinstance(item, dict) and item.get("evidence_id")
    }
    unique_hyp_ids = list(dict.fromkeys(str(eid) for eid in hypothesis_evidence_ids))
    hypothesis_evidence_set = set(unique_hyp_ids)
    as_of_dt = _parse_utc(as_of_utc) if as_of_utc else None

    active_items = [indexed_evidence[eid] for eid in unique_hyp_ids if eid in indexed_evidence]
    family_roots = _resolve_family_roots(active_items)

    ledger: list[dict[str, Any]] = []
    for claim_rank, claim_text in enumerate(claims, start=1):
        support_ids: list[str] = []
        contradict_ids: list[str] = []
        neutral_ids: list[str] = []
        irrelevant_ids: list[str] = []
        excluded_future_ids: list[str] = []

        # Track per-independent-family max weight so syndicated copies never inflate evidence weight.
        support_family_weights: dict[str, float] = {}
        contradict_family_weights: dict[str, float] = {}
        family_member_counts: dict[str, int] = defaultdict(int)

        for evidence_id in unique_hyp_ids:
            item = indexed_evidence.get(evidence_id)
            if not item:
                continue

            if as_of_dt is not None:
                pub_raw = item.get("published_utc") or (
                    item.get("source", {}).get("published_utc") if isinstance(item.get("source"), dict) else None
                )
                pub_dt = _parse_utc(pub_raw)
                if pub_dt is not None and pub_dt > as_of_dt:
                    excluded_future_ids.append(evidence_id)
                    continue

            classified = classify_evidence_for_claim(
                claim_text,
                item,
                hypothesis_evidence_ids=hypothesis_evidence_set,
            )
            fam = family_roots.get(evidence_id, f"evidence:{evidence_id}")

            if classified.label == "supporting":
                support_ids.append(evidence_id)
                family_member_counts[fam] += 1
                prev = support_family_weights.get(fam, 0.0)
                if classified.weighted_score > prev:
                    support_family_weights[fam] = classified.weighted_score
            elif classified.label == "contradicting":
                contradict_ids.append(evidence_id)
                family_member_counts[fam] += 1
                prev = contradict_family_weights.get(fam, 0.0)
                if classified.weighted_score > prev:
                    contradict_family_weights[fam] = classified.weighted_score
            else:
                neutral_ids.append(evidence_id)
                if classified.entailment_label == "IRRELEVANT":
                    irrelevant_ids.append(evidence_id)

        weighted_support = sum(support_family_weights.values())
        weighted_contradiction = sum(contradict_family_weights.values())
        independent_support_families = len(support_family_weights)
        independent_contradiction_families = len(contradict_family_weights)
        independent_evidence_families = len(set(support_family_weights) | set(contradict_family_weights))
        deduplicated_copy_count = sum(max(cnt - 1, 0) for cnt in family_member_counts.values())

        eligible_families = len(
            {
                family_roots.get(eid, f"evidence:{eid}")
                for eid in unique_hyp_ids
                if eid in indexed_evidence and eid not in excluded_future_ids
            }
        )
        coverage_score = round(
            min(1.0, independent_evidence_families / max(min(eligible_families, 3), 1)),
            4,
        )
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
            f"support={weighted_support:.3f} ({independent_support_families} independent families), "
            f"contradiction={weighted_contradiction:.3f} ({independent_contradiction_families} independent families), "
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
                "irrelevant_evidence_ids": irrelevant_ids,
                "excluded_future_evidence_ids": excluded_future_ids,
                "independent_support_families": independent_support_families,
                "independent_contradiction_families": independent_contradiction_families,
                "independent_evidence_families": independent_evidence_families,
                "deduplicated_copy_count": deduplicated_copy_count,
                "source_weighted_support": round(weighted_support, 4),
                "source_weighted_contradiction": round(weighted_contradiction, 4),
                "evidence_balance": evidence_balance,
                "coverage_score": coverage_score,
                "contradiction_severity": contradiction_severity,
                "verdict": verdict,
                "calibrated_truth_probability": None,
                "confidence_explanation": confidence_explanation,
            }
        )
    return ledger


def summarize_hypothesis_adjudication(claim_ledger: list[dict[str, Any]]) -> dict[str, Any]:
    verdict_counts = {"supported": 0, "mixed": 0, "unresolved": 0, "unsupported": 0}
    support = 0.0
    contradiction = 0.0
    coverage = 0.0
    ind_support = 0
    ind_contradiction = 0
    ind_total = 0
    for claim in claim_ledger:
        verdict = claim.get("verdict")
        if verdict in verdict_counts:
            verdict_counts[verdict] += 1
        support += float(claim.get("source_weighted_support", 0.0))
        contradiction += float(claim.get("source_weighted_contradiction", 0.0))
        coverage += float(claim.get("coverage_score", 0.0))
        ind_support += int(claim.get("independent_support_families", 0))
        ind_contradiction += int(claim.get("independent_contradiction_families", 0))
        ind_total += int(claim.get("independent_evidence_families", 0))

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
        "independent_support_families": ind_support,
        "independent_contradiction_families": ind_contradiction,
        "independent_evidence_families": ind_total,
        "source_weighted_support": round(support, 4),
        "source_weighted_contradiction": round(contradiction, 4),
        "evidence_balance": net_balance,
        "coverage_score": avg_coverage,
        "contradiction_severity": contradiction_severity,
        "verdict": verdict,
        "calibrated_truth_probability": None,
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
        "calibrated_truth_probability": None,
        "final_confidence_rationale": rationale,
    }
