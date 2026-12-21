from __future__ import annotations

from typing import Any

CRITIC_ROLES: tuple[str, ...] = (
    "contradiction_critic",
    "alternative_mechanism_critic",
    "evidence_quality_critic",
    "overconfidence_critic",
    "carryover_bias_critic",
)


def _round(v: float) -> float:
    return round(max(0.0, min(1.0, float(v))), 4)


def _claim_ids(hypothesis: dict[str, Any]) -> list[str]:
    return [str(c.get("claim_id")) for c in hypothesis.get("claim_ledger", []) if c.get("claim_id")]


def _severity_from_claims(claims: list[dict[str, Any]]) -> float:
    max_severity = 0.0
    for claim in claims:
        severity = str(claim.get("contradiction_severity", "none"))
        weight = {"none": 0.0, "minor": 0.35, "moderate": 0.65, "major": 0.9}.get(severity, 0.2)
        if claim.get("verdict") == "unsupported":
            weight = max(weight, 0.85)
        if claim.get("verdict") == "unresolved":
            weight = max(weight, 0.6)
        max_severity = max(max_severity, weight)
    return _round(max_severity)


def build_adversarial_bundle(
    *,
    run_id: str,
    query: str,
    hypotheses: list[dict[str, Any]],
    ranking: list[dict[str, Any]],
    selected_hypothesis_id: str | None,
    carryover_unresolved_items: list[dict[str, Any]],
    evidence_gap_records: list[dict[str, Any]],
    artifact_schema_version: str,
) -> dict[str, dict[str, Any]]:
    hypothesis_by_id = {str(h.get("hypothesis_id")): h for h in hypotheses if h.get("hypothesis_id")}
    pre_winner_id = str(selected_hypothesis_id or "")
    pre_winner = hypothesis_by_id.get(pre_winner_id, {})

    critic_objections = _build_critic_objections(
        query=query,
        pre_winner=pre_winner,
        all_hypotheses=hypotheses,
        carryover_unresolved_items=carryover_unresolved_items,
        evidence_gap_records=evidence_gap_records,
    )

    alternates = _build_alternate_explanations(
        pre_winner=pre_winner,
        ranking=ranking,
        hypotheses=hypotheses,
        carryover_unresolved_items=carryover_unresolved_items,
        evidence_gap_records=evidence_gap_records,
    )

    score_summary = _build_score_summary(pre_winner, critic_objections, alternates)
    anti_self_confirmation = _build_anti_self_confirmation(pre_winner_id, critic_objections, alternates, score_summary)

    post_winner_id = pre_winner_id
    if score_summary["winner_stability_under_attack"] < 0.45 and alternates:
        strongest_alternate = sorted(alternates, key=lambda row: (-float(row["viability_score"]), row["alternate_explanation_id"]))[0]
        if strongest_alternate["linked_hypothesis_id"]:
            post_winner_id = str(strongest_alternate["linked_hypothesis_id"])

    winner_survival = _build_winner_survival_report(
        pre_winner_id=pre_winner_id,
        post_winner_id=post_winner_id,
        score_summary=score_summary,
        anti_self_confirmation=anti_self_confirmation,
        objections=critic_objections,
        alternates=alternates,
    )

    critic_report = {
        "run_id": run_id,
        "query": query,
        "artifact_schema_version": artifact_schema_version,
        "critic_roles": list(CRITIC_ROLES),
        "objections": critic_objections,
        "objection_count": len(critic_objections),
    }
    alternate_report = {
        "run_id": run_id,
        "query": query,
        "artifact_schema_version": artifact_schema_version,
        "alternates": alternates,
        "alternate_count": len(alternates),
    }
    anti_report = {
        "run_id": run_id,
        "query": query,
        "artifact_schema_version": artifact_schema_version,
        **anti_self_confirmation,
    }
    score_report = {
        "run_id": run_id,
        "query": query,
        "artifact_schema_version": artifact_schema_version,
        **score_summary,
    }
    winner_report = {
        "run_id": run_id,
        "query": query,
        "artifact_schema_version": artifact_schema_version,
        **winner_survival,
    }
    return {
        "adversarial_critic_report": critic_report,
        "alternate_explanations": alternate_report,
        "anti_self_confirmation_report": anti_report,
        "adversarial_score_summary": score_report,
        "winner_survival_report": winner_report,
    }


def _build_critic_objections(
    *,
    query: str,
    pre_winner: dict[str, Any],
    all_hypotheses: list[dict[str, Any]],
    carryover_unresolved_items: list[dict[str, Any]],
    evidence_gap_records: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    winner_id = str(pre_winner.get("hypothesis_id", ""))
    claims = list(pre_winner.get("claim_ledger", []))
    unresolved_claims = [c for c in claims if c.get("verdict") == "unresolved"]
    major_contradictions = [c for c in claims if c.get("contradiction_severity") in {"moderate", "major"}]
    objections: list[dict[str, Any]] = []

    objections.append(
        {
            "objection_id": f"{winner_id}:obj:contradiction",
            "critic_role_id": "contradiction_critic",
            "target_hypothesis_id": winner_id,
            "target_claim_ids": [str(c.get("claim_id")) for c in major_contradictions] or _claim_ids(pre_winner)[:1],
            "severity": _severity_from_claims(major_contradictions or claims),
            "status": "resolved" if not major_contradictions else "unresolved",
            "rationale": "Contradiction pressure remains on claims with moderate/major contradiction severity.",
            "provenance": {
                "claim_count": len(claims),
                "major_contradiction_count": len(major_contradictions),
                "query": query,
            },
        }
    )

    competitor = sorted(
        [h for h in all_hypotheses if h.get("hypothesis_id") != winner_id],
        key=lambda row: (-float(row.get("final_confidence", 0.0)), row.get("hypothesis_id", "")),
    )
    alternative_target = competitor[0] if competitor else {}
    objections.append(
        {
            "objection_id": f"{winner_id}:obj:alt_mechanism",
            "critic_role_id": "alternative_mechanism_critic",
            "target_hypothesis_id": winner_id,
            "target_claim_ids": _claim_ids(pre_winner)[:2],
            "severity": _round(0.45 + 0.35 * float(alternative_target.get("final_confidence", 0.0))),
            "status": "unresolved" if alternative_target else "resolved",
            "rationale": "A plausible competing mechanism remains in the hypothesis pool.",
            "provenance": {
                "alternate_hypothesis_id": alternative_target.get("hypothesis_id"),
                "alternate_final_confidence": alternative_target.get("final_confidence", 0.0),
            },
        }
    )

    low_coverage = [c for c in claims if float(c.get("coverage_score", 0.0)) < 0.5]
    objections.append(
        {
            "objection_id": f"{winner_id}:obj:evidence_quality",
            "critic_role_id": "evidence_quality_critic",
            "target_hypothesis_id": winner_id,
            "target_claim_ids": [str(c.get("claim_id")) for c in low_coverage] or _claim_ids(pre_winner)[:1],
            "severity": _round(0.3 + 0.12 * len(low_coverage) + 0.04 * len(evidence_gap_records)),
            "status": "unresolved" if low_coverage else "partially_resolved",
            "rationale": "Coverage and evidence diversity are still limited in parts of the winning explanation.",
            "provenance": {"low_coverage_claims": len(low_coverage), "gap_count": len(evidence_gap_records)},
        }
    )

    winner_conf = float(pre_winner.get("final_confidence", pre_winner.get("confidence", 0.0)))
    unsupported_or_unresolved = sum(1 for c in claims if c.get("verdict") in {"unsupported", "unresolved"})
    objections.append(
        {
            "objection_id": f"{winner_id}:obj:overconfidence",
            "critic_role_id": "overconfidence_critic",
            "target_hypothesis_id": winner_id,
            "target_claim_ids": _claim_ids(pre_winner),
            "severity": _round(max(0.0, winner_conf - 0.55) + 0.08 * unsupported_or_unresolved),
            "status": "unresolved" if winner_conf > 0.7 and unsupported_or_unresolved else "partially_resolved",
            "rationale": "Confidence may overrun unresolved claim pressure.",
            "provenance": {"winner_confidence": winner_conf, "unresolved_or_unsupported_claims": unsupported_or_unresolved},
        }
    )

    objections.append(
        {
            "objection_id": f"{winner_id}:obj:carryover_bias",
            "critic_role_id": "carryover_bias_critic",
            "target_hypothesis_id": winner_id,
            "target_claim_ids": [str(c.get("claim_id")) for c in unresolved_claims] or _claim_ids(pre_winner)[:1],
            "severity": _round(min(1.0, 0.2 + 0.12 * len(carryover_unresolved_items))),
            "status": "unresolved" if carryover_unresolved_items else "resolved",
            "rationale": "Prior unresolved lines may anchor current winner selection.",
            "provenance": {"carryover_unresolved_items": len(carryover_unresolved_items)},
        }
    )
    return objections


def _build_alternate_explanations(
    *,
    pre_winner: dict[str, Any],
    ranking: list[dict[str, Any]],
    hypotheses: list[dict[str, Any]],
    carryover_unresolved_items: list[dict[str, Any]],
    evidence_gap_records: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    winner_id = str(pre_winner.get("hypothesis_id", ""))
    hypothesis_by_id = {str(h.get("hypothesis_id")): h for h in hypotheses if h.get("hypothesis_id")}
    alternatives: list[dict[str, Any]] = []
    seen_hypothesis_ids: set[str] = set()

    for rank_row in ranking:
        hyp_id = str(rank_row.get("hypothesis_id", ""))
        if not hyp_id or hyp_id == winner_id or hyp_id in seen_hypothesis_ids:
            continue
        seen_hypothesis_ids.add(hyp_id)
        hyp = hypothesis_by_id.get(hyp_id, {})
        unresolved = sum(1 for c in hyp.get("claim_ledger", []) if c.get("verdict") == "unresolved")
        viability = _round(0.35 + 0.45 * float(hyp.get("final_confidence", hyp.get("confidence", 0.0))) + 0.04 * unresolved)
        alternatives.append(
            {
                "alternate_explanation_id": f"alt:{hyp_id}",
                "linked_hypothesis_id": hyp_id,
                "source_type": "previously_ranked_hypothesis",
                "rationale": "Competing explanation preserved from revised ranking as adversarial challenger.",
                "driving_claim_ids": _claim_ids(hyp)[:3],
                "triggered_by": ["previously_rejected_hypothesis"],
                "viability_score": viability,
                "status": "viable" if viability >= 0.5 else "weak",
                "provenance": {
                    "rank": rank_row.get("rank"),
                    "final_confidence": hyp.get("final_confidence", hyp.get("confidence", 0.0)),
                    "final_support_score": hyp.get("final_support_score", hyp.get("support_score", 0.0)),
                },
            }
        )

    contradiction_claims = [c for c in pre_winner.get("claim_ledger", []) if c.get("contradiction_severity") in {"moderate", "major"}]
    if contradiction_claims:
        alternatives.append(
            {
                "alternate_explanation_id": "alt:contradictory-evidence-cluster",
                "linked_hypothesis_id": None,
                "source_type": "contradictory_evidence",
                "rationale": "Contradictory evidence cluster suggests a distinct explanatory path.",
                "driving_claim_ids": [str(c.get("claim_id")) for c in contradiction_claims],
                "triggered_by": ["contradictory_evidence", "weak_coverage"],
                "viability_score": _round(0.4 + 0.1 * len(contradiction_claims) + 0.03 * len(evidence_gap_records)),
                "status": "viable",
                "provenance": {"contradiction_claim_count": len(contradiction_claims), "gap_count": len(evidence_gap_records)},
            }
        )

    if carryover_unresolved_items:
        alternatives.append(
            {
                "alternate_explanation_id": "alt:carryover-unresolved-line",
                "linked_hypothesis_id": None,
                "source_type": "carryover_unresolved_items",
                "rationale": "Unresolved carryover items indicate an alternate unresolved pathway.",
                "driving_claim_ids": [
                    str(row["mapped_current_claim_id"])
                    for row in carryover_unresolved_items[:3]
                    if row.get("mapped_current_claim_id") is not None
                    and str(row["mapped_current_claim_id"]).strip()
                ],
                "triggered_by": ["carryover_unresolved_items", "unresolved_claims"],
                "viability_score": _round(min(0.9, 0.38 + 0.06 * len(carryover_unresolved_items))),
                "status": "viable",
                "provenance": {"carryover_item_count": len(carryover_unresolved_items)},
            }
        )

    return alternatives[:6]


def _build_score_summary(pre_winner: dict[str, Any], objections: list[dict[str, Any]], alternates: list[dict[str, Any]]) -> dict[str, Any]:
    objection_severity = _round(sum(float(row.get("severity", 0.0)) for row in objections) / max(1, len(objections)))
    alt_viability = _round(max([float(row.get("viability_score", 0.0)) for row in alternates] or [0.0]))
    unresolved_objections = sum(1 for row in objections if row.get("status") == "unresolved")
    self_confirmation_risk = _round(
        0.5 * objection_severity + 0.35 * alt_viability + 0.15 * (unresolved_objections / max(1, len(objections)))
    )
    winner_stability = _round(1.0 - min(0.9, 0.6 * objection_severity + 0.4 * alt_viability))
    raw_confidence = float(pre_winner.get("final_confidence", pre_winner.get("confidence", 0.0)))
    confidence_penalty = _round(min(0.35, 0.22 * self_confirmation_risk + 0.08 * (unresolved_objections / max(1, len(objections)))))
    adjusted_confidence = _round(max(0.0, raw_confidence - confidence_penalty))

    return {
        "formula_version": "adversarial-v1-bounded-transparent",
        "objection_severity": objection_severity,
        "alternate_explanation_viability": alt_viability,
        "self_confirmation_risk": self_confirmation_risk,
        "winner_stability_under_attack": winner_stability,
        "unresolved_objection_count": unresolved_objections,
        "confidence_penalty": confidence_penalty,
        "pre_adversarial_confidence": _round(raw_confidence),
        "post_adversarial_confidence": adjusted_confidence,
    }


def _build_anti_self_confirmation(
    pre_winner_id: str,
    objections: list[dict[str, Any]],
    alternates: list[dict[str, Any]],
    score_summary: dict[str, Any],
) -> dict[str, Any]:
    strongest_objection = sorted(objections, key=lambda row: (-float(row.get("severity", 0.0)), row.get("objection_id", "")))[0]
    viable_alternates = [row for row in alternates if float(row.get("viability_score", 0.0)) >= 0.5]
    strongest_alt = sorted(
        viable_alternates, key=lambda row: (-float(row.get("viability_score", 0.0)), row.get("alternate_explanation_id", ""))
    )
    strongest_alt_row = strongest_alt[0] if strongest_alt else None
    winner_changed = bool(
        score_summary["winner_stability_under_attack"] < 0.45
        and strongest_alt_row
        and strongest_alt_row.get("linked_hypothesis_id")
        and str(strongest_alt_row["linked_hypothesis_id"]) != pre_winner_id
    )
    return {
        "checks": {
            "strongest_objection_not_yet_resolved": {
                "objection_id": strongest_objection.get("objection_id"),
                "critic_role_id": strongest_objection.get("critic_role_id"),
                "is_unresolved": strongest_objection.get("status") == "unresolved",
                "severity": strongest_objection.get("severity", 0.0),
            },
            "strongest_alternate_explanation_still_viable": {
                "alternate_explanation_id": (strongest_alt_row or {}).get("alternate_explanation_id"),
                "linked_hypothesis_id": (strongest_alt_row or {}).get("linked_hypothesis_id"),
                "viability_score": float((strongest_alt_row or {}).get("viability_score", 0.0)),
                "is_viable": bool(strongest_alt_row),
            },
            "winner_changed_after_adversarial_review": winner_changed,
            "confidence_penalty_applied_due_to_unresolved_pressure": score_summary["confidence_penalty"] > 0.0,
        },
        "summary": {
            "pre_adversarial_winner_hypothesis_id": pre_winner_id,
            "winner_changed": winner_changed,
            "confidence_penalty": score_summary["confidence_penalty"],
            "self_confirmation_risk": score_summary["self_confirmation_risk"],
        },
    }


def _build_winner_survival_report(
    *,
    pre_winner_id: str,
    post_winner_id: str,
    score_summary: dict[str, Any],
    anti_self_confirmation: dict[str, Any],
    objections: list[dict[str, Any]],
    alternates: list[dict[str, Any]],
) -> dict[str, Any]:
    winner_changed = pre_winner_id != post_winner_id
    return {
        "pre_adversarial_winner_hypothesis_id": pre_winner_id,
        "post_adversarial_winner_hypothesis_id": post_winner_id,
        "winner_survived": not winner_changed,
        "winner_changed_after_adversarial_review": winner_changed,
        "confidence_reduced": score_summary["post_adversarial_confidence"] < score_summary["pre_adversarial_confidence"],
        "confidence_penalty": score_summary["confidence_penalty"],
        "objections_raised": [
            {
                "objection_id": row.get("objection_id"),
                "critic_role_id": row.get("critic_role_id"),
                "severity": row.get("severity"),
                "status": row.get("status"),
            }
            for row in objections
        ],
        "alternate_explanations_considered": [
            {
                "alternate_explanation_id": row.get("alternate_explanation_id"),
                "linked_hypothesis_id": row.get("linked_hypothesis_id"),
                "viability_score": row.get("viability_score"),
                "status": row.get("status"),
            }
            for row in alternates
        ],
        "anti_self_confirmation_checks": anti_self_confirmation.get("checks", {}),
    }
