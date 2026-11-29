from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _tokenize(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", text.lower()) if len(t) > 2}


def lexical_similarity(left: str, right: str) -> float:
    left_tokens = _tokenize(left)
    right_tokens = _tokenize(right)
    if not left_tokens or not right_tokens:
        return 0.0
    overlap = len(left_tokens & right_tokens)
    return overlap / max(len(left_tokens), len(right_tokens))


def build_cross_run_memory_snapshot(*, run_id: str, hypotheses: dict[str, Any], final_result: dict[str, Any]) -> dict[str, Any]:
    ranking = list(hypotheses.get("ranking", []))
    selected_hypothesis_id = final_result.get("selected_hypothesis_id") or hypotheses.get("selected_hypothesis_id")
    claim_ledger = list(final_result.get("selected_claim_ledger", []))
    unresolved_claims = [
        {
            "claim_id": row.get("claim_id"),
            "hypothesis_id": row.get("hypothesis_id"),
            "claim_text": row.get("claim_text"),
            "verdict": row.get("verdict"),
            "confidence_explanation": row.get("confidence_explanation"),
        }
        for row in claim_ledger
        if row.get("verdict") in {"unresolved", "mixed"}
    ]
    evidence_gap_records = list(final_result.get("evidence_gap_records", []))
    followup = list(final_result.get("followup_retrieval_results", []))
    challenger = list(final_result.get("challenger_retrieval_results", []))
    adaptive = dict(final_result.get("adaptive_reasoning_summary", {}))

    useful_followups = [
        {
            "query": row.get("query"),
            "gap_id": row.get("gap_id"),
            "claim_id": row.get("claim_id"),
            "hypothesis_id": row.get("hypothesis_id"),
        }
        for row in followup
        if row.get("query")
    ]
    challenger_queries = [
        {
            "query": row.get("query"),
            "gap_id": row.get("gap_id"),
            "claim_id": row.get("claim_id"),
            "hypothesis_id": row.get("hypothesis_id"),
        }
        for row in challenger
        if row.get("query")
    ]

    return {
        "run_id": run_id,
        "artifact_schema_version": hypotheses.get("artifact_schema_version") or final_result.get("artifact_schema_version"),
        "generated_at_utc": _now_iso(),
        "query": final_result.get("query") or hypotheses.get("query"),
        "project_id": final_result.get("run_metadata", {}).get("query_snapshot", {}).get("project_id"),
        "selected_hypothesis": {
            "hypothesis_id": selected_hypothesis_id,
            "statement": next(
                (row.get("statement") for row in hypotheses.get("hypotheses", []) if row.get("hypothesis_id") == selected_hypothesis_id),
                None,
            ),
        },
        "hypothesis_ranking": [
            {
                "rank": row.get("rank"),
                "hypothesis_id": row.get("hypothesis_id"),
                "statement": row.get("statement"),
                "selected": bool(row.get("selected", False)),
                "final_confidence": row.get("final_confidence", row.get("confidence")),
            }
            for row in ranking
        ],
        "claim_ledger": [
            {
                "claim_id": row.get("claim_id"),
                "hypothesis_id": row.get("hypothesis_id"),
                "claim_text": row.get("claim_text"),
                "verdict": row.get("verdict"),
                "source_weighted_support": row.get("source_weighted_support"),
                "source_weighted_contradiction": row.get("source_weighted_contradiction"),
            }
            for row in claim_ledger
        ],
        "unresolved_claims": unresolved_claims,
        "evidence_gaps": [
            {
                "gap_id": row.get("gap_id"),
                "claim_id": row.get("claim_id"),
                "hypothesis_id": row.get("hypothesis_id"),
                "gap_type": row.get("gap_type"),
                "description": row.get("description"),
            }
            for row in evidence_gap_records
        ],
        "useful_followup_queries": useful_followups[:15],
        "challenger_queries": challenger_queries[:15],
        "stop_reasons": list(adaptive.get("stop_rules_fired", [])),
        "convergence_summary": {
            "rounds_run": adaptive.get("rounds_run", 0),
            "max_rounds": adaptive.get("max_rounds", 0),
            "claims_changed_after_followup": adaptive.get("claims_changed_after_followup", 0),
            "converged": "round_converged_without_gaps" in adaptive.get("stop_rules_fired", []),
        },
    }


def load_prior_run_memory_snapshots(
    *,
    artifacts_dir: str,
    query: str,
    project_id: str | None,
    bootstrap_limit: int,
    explicit_run_ids: list[str] | None = None,
) -> list[dict[str, Any]]:
    run_root = Path(artifacts_dir).resolve() / "runs"
    if not run_root.is_dir() or run_root.resolve() != run_root:
        return []

    candidates: list[tuple[float, dict[str, Any]]] = []
    for run_dir in sorted(run_root.iterdir()):
        run_id = run_dir.name
        if explicit_run_ids and run_id not in explicit_run_ids:
            continue
        file = run_dir / "cross_run_memory_snapshot.json"
        try:
            if not run_dir.is_dir() or run_dir.resolve() != run_dir:
                continue
            if not file.is_file() or file.resolve() != file:
                continue
            snapshot = json.loads(file.read_text(encoding="utf-8"))
            if not isinstance(snapshot, dict):
                raise ValueError("snapshot must be a JSON object")
            if not isinstance(snapshot.get("selected_hypothesis", {}), dict):
                raise ValueError("invalid selected hypothesis")
            for key in ("hypothesis_ranking", "claim_ledger", "unresolved_claims",
                        "evidence_gaps", "useful_followup_queries", "challenger_queries"):
                rows = snapshot.get(key, [])
                if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
                    raise ValueError("invalid snapshot collection")
            reasons = snapshot.get("stop_reasons", [])
            if not isinstance(reasons, list) or any(not isinstance(reason, str) for reason in reasons):
                raise ValueError("invalid stop reasons")
        except (OSError, ValueError, UnicodeError, RuntimeError):
            logging.getLogger(__name__).warning("Ignoring invalid prior memory snapshot: %r", run_id)
            continue
        # Never silently reattribute a prior snapshot or expose its content
        # across project boundaries, even when an explicit ID is supplied.
        if snapshot.get("run_id") != run_id:
            continue
        if snapshot.get("project_id") != project_id:
            continue
        match_reason = "lexical_similarity"
        score = lexical_similarity(query, str(snapshot.get("query", "")))
        if snapshot.get("query") == query:
            score = 1.0
            match_reason = "exact_query"
        if project_id and snapshot.get("project_id") == project_id:
            score = max(score, 0.95)
            match_reason = "project_id"
        if explicit_run_ids:
            score = max(score, 0.98)
            match_reason = "explicit_run_id"
        if score < 0.35 and not explicit_run_ids:
            continue
        snapshot["match"] = {"score": round(score, 4), "reason": match_reason}
        candidates.append((score, snapshot))

    if explicit_run_ids:
        # Preserve operator-specified precedence, especially the continuation
        # parent, rather than letting lexical scores displace it at the limit.
        priority = {run_id: idx for idx, run_id in enumerate(dict.fromkeys(explicit_run_ids))}
        candidates.sort(key=lambda item: priority[item[1]["run_id"]])
    else:
        candidates.sort(key=lambda item: item[0], reverse=True)
    selected = [row for _score, row in candidates[: max(1, bootstrap_limit)]]
    return selected


def build_reused_prior_run_items(*, snapshots: list[dict[str, Any]], current_query: str) -> dict[str, Any]:
    seed_hypotheses: list[dict[str, Any]] = []
    watchlist_claims: list[dict[str, Any]] = []
    seed_gaps: list[dict[str, Any]] = []
    followup_queries: list[dict[str, Any]] = []
    challenger_queries: list[dict[str, Any]] = []

    for snap in snapshots:
        run_id = snap.get("run_id")
        selected = snap.get("selected_hypothesis", {})
        if selected.get("hypothesis_id"):
            seed_hypotheses.append(
                {
                    "source_run_id": run_id,
                    "match": snap.get("match", {}),
                    "hypothesis_id": selected.get("hypothesis_id"),
                    "statement": selected.get("statement"),
                    "reuse_type": "selected_seed",
                    "query": snap.get("query"),
                }
            )

        ranking = list(snap.get("hypothesis_ranking", []))
        rejected = [row for row in ranking if not row.get("selected", False)]
        for row in rejected[:2]:
            seed_hypotheses.append(
                {
                    "source_run_id": run_id,
                    "match": snap.get("match", {}),
                    "hypothesis_id": row.get("hypothesis_id"),
                    "statement": row.get("statement"),
                    "reuse_type": "previously_rejected",
                    "previously_weak_or_rejected": True,
                    "query": snap.get("query"),
                }
            )

        for row in snap.get("unresolved_claims", [])[:6]:
            watchlist_claims.append({"source_run_id": run_id, "match": snap.get("match", {}), **row})

        for row in snap.get("evidence_gaps", [])[:6]:
            seed_gaps.append({"source_run_id": run_id, "match": snap.get("match", {}), **row})

        followup_queries.extend(
            {
                "source_run_id": run_id,
                "query": row.get("query"),
                "gap_id": row.get("gap_id"),
                "claim_id": row.get("claim_id"),
            }
            for row in snap.get("useful_followup_queries", [])[:8]
            if row.get("query")
        )
        challenger_queries.extend(
            {
                "source_run_id": run_id,
                "query": row.get("query"),
                "gap_id": row.get("gap_id"),
                "claim_id": row.get("claim_id"),
            }
            for row in snap.get("challenger_queries", [])[:8]
            if row.get("query")
        )

    return {
        "query": current_query,
        "source_run_ids": [snap.get("run_id") for snap in snapshots],
        "seed_hypotheses": seed_hypotheses[:12],
        "watchlist_unresolved_claims": watchlist_claims[:20],
        "seed_evidence_gaps": seed_gaps[:20],
        "proposed_followup_queries": followup_queries[:20],
        "proposed_challenger_queries": challenger_queries[:20],
    }


def map_carryover_unresolved_items(
    *,
    prior_items: dict[str, Any],
    selected_claim_ledger: list[dict[str, Any]],
    current_evidence_gaps: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    current_by_text = {str(row.get("claim_text", "")).lower(): row for row in selected_claim_ledger}
    current_gaps_by_claim = {str(row.get("claim_id")): row for row in current_evidence_gaps}
    mapped: list[dict[str, Any]] = []
    for row in prior_items.get("watchlist_unresolved_claims", []):
        prior_text = str(row.get("claim_text", "")).lower()
        prior_claim_id = str(row.get("claim_id", ""))
        matched = current_by_text.get(prior_text)
        if not matched:
            # try fuzzy match
            matched = next(
                (
                    claim
                    for claim in selected_claim_ledger
                    if lexical_similarity(str(claim.get("claim_text", "")), str(row.get("claim_text", ""))) >= 0.65
                ),
                None,
            )
        status = "remained_unresolved"
        if matched:
            verdict = matched.get("verdict")
            if verdict in {"supported", "unsupported"}:
                status = "resolved"
            elif verdict == "mixed":
                status = "partially_improved"
            else:
                status = "remained_unresolved"

        mapped.append(
            {
                "source_run_id": row.get("source_run_id"),
                "prior_claim_id": row.get("claim_id"),
                "prior_claim_text": row.get("claim_text"),
                "prior_verdict": row.get("verdict"),
                "mapped_current_claim_id": matched.get("claim_id") if matched else None,
                "mapped_current_verdict": matched.get("verdict") if matched else None,
                "carryover_status": status,
                "lineage": {
                    "prior_claim_id": prior_claim_id,
                    "current_claim_id": matched.get("claim_id") if matched else None,
                    "gap_still_present": bool(matched and current_gaps_by_claim.get(str(matched.get("claim_id")))),
                },
            }
        )
    return mapped


def build_cross_run_delta_summary(
    *,
    run_id: str,
    reused_items: dict[str, Any],
    carryover_items: list[dict[str, Any]],
    prior_snapshots: list[dict[str, Any]],
    selected_hypothesis_id: str | None,
    selected_claim_ledger: list[dict[str, Any]],
    current_stop_reasons: list[str],
    current_ranking: list[dict[str, Any]],
) -> dict[str, Any]:
    prior = prior_snapshots[0] if prior_snapshots else {}
    prior_verdicts = {row.get("claim_id"): row.get("verdict") for row in prior.get("claim_ledger", [])}
    current_verdicts = {row.get("claim_id"): row.get("verdict") for row in selected_claim_ledger}
    confidence_changes = []
    prior_conf_map = {row.get("hypothesis_id"): row.get("final_confidence") for row in prior.get("hypothesis_ranking", [])}
    for row in current_ranking:
        hyp_id = row.get("hypothesis_id")
        if hyp_id in prior_conf_map:
            confidence_changes.append(
                {
                    "hypothesis_id": hyp_id,
                    "prior_confidence": prior_conf_map[hyp_id],
                    "current_confidence": row.get("final_confidence", row.get("confidence")),
                    "delta": round(
                        float(row.get("final_confidence", row.get("confidence", 0.0)))
                        - float(prior_conf_map[hyp_id] or 0.0),
                        4,
                    ),
                }
            )

    resolved = [row for row in carryover_items if row.get("carryover_status") == "resolved"]
    return {
        "run_id": run_id,
        "artifact_schema_version": prior.get("artifact_schema_version"),
        "generated_at_utc": _now_iso(),
        "source_run_ids": reused_items.get("source_run_ids", []),
        "reused_hypotheses_count": len(reused_items.get("seed_hypotheses", [])),
        "reused_unresolved_claims_count": len(reused_items.get("watchlist_unresolved_claims", [])),
        "reused_followup_query_count": len(reused_items.get("proposed_followup_queries", [])),
        "prior_selected_hypothesis_id": prior.get("selected_hypothesis", {}).get("hypothesis_id"),
        "current_selected_hypothesis_id": selected_hypothesis_id,
        "selected_hypothesis_changed": prior.get("selected_hypothesis", {}).get("hypothesis_id") != selected_hypothesis_id,
        "prior_vs_current_verdicts": {
            "prior": prior_verdicts,
            "current": current_verdicts,
        },
        "resolved_carryover_claims": [row.get("prior_claim_id") for row in resolved],
        "newly_introduced_claims": [
            row.get("claim_id")
            for row in selected_claim_ledger
            if row.get("claim_id") not in set(prior_verdicts.keys())
        ],
        "confidence_changes": confidence_changes,
        "prior_stop_reasons": list(prior.get("stop_reasons", [])),
        "current_stop_reasons": list(current_stop_reasons),
        "stop_reason_diff": {
            "removed": sorted(set(prior.get("stop_reasons", [])) - set(current_stop_reasons)),
            "added": sorted(set(current_stop_reasons) - set(prior.get("stop_reasons", []))),
        },
    }
