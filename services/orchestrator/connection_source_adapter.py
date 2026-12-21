"""Fail-closed projection of legacy retrieval packets into reviewed evidence.

Legacy retrieval rank, snippet text and keyword negation are never claim
entailment or provenance. Independent acceptance requires a caller-supplied
review receipt ID already authorized by its canonical review registry.
This module does NOT authenticate the registry or write state.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime
from math import isfinite
from typing import Any

from services.orchestrator.connection_discovery import (
    EvidenceRecord,
    _eligible,
    parse_utc,
)


@dataclass(frozen=True)
class ReviewReceipt:
    receipt_id: str
    evidence_id: str
    project_id: str
    source_id: str
    source_uri: str
    source_family_id: str
    primary_source_id: str
    published_utc: str
    captured_utc: str
    reviewed_utc: str
    source_span_id: str
    stance: str


@dataclass(frozen=True)
class EvidenceProjection:
    status: str
    accepted: tuple[EvidenceRecord, ...]
    quarantined_evidence_ids: tuple[str, ...]
    quarantined_count: int
    auto_deployed: bool = False


def _receipt_valid(row: ReviewReceipt, *, cutoff: datetime) -> bool:
    text = (
        row.receipt_id, row.evidence_id, row.project_id, row.source_id,
        row.source_uri, row.source_family_id, row.primary_source_id,
        row.source_span_id,
    )
    if any(not isinstance(value, str) or not value.strip() for value in text):
        return False
    if row.stance not in ("SUPPORT", "REFUTE", "MENTION", "IRRELEVANT", "UNKNOWN"):
        return False
    try:
        published = parse_utc(row.published_utc)
        captured = parse_utc(row.captured_utc)
        reviewed = parse_utc(row.reviewed_utc)
    except (TypeError, ValueError):
        return False
    return published <= captured <= reviewed <= cutoff


def adapt_retrieval_package(
    package: dict[str, Any],
    *,
    project_id: str,
    as_of_utc: str,
    allowed_projects: frozenset[str],
    review_receipts: tuple[ReviewReceipt, ...],
    trusted_receipt_ids: frozenset[str],
) -> EvidenceProjection:
    """Quarantine incomplete legacy packets. Never infer evidence stance."""
    if project_id not in allowed_projects:
        return EvidenceProjection("BLOCKED_SCOPE", (), (), 0)
    if not isinstance(package, dict) or not package.get("run_id"):
        return EvidenceProjection("INVALID_PACKAGE", (), (), 0)
    run_meta = package.get("run_metadata", {})
    if isinstance(run_meta, dict):
        snapshot = run_meta.get("query_snapshot", {})
        if isinstance(snapshot, dict):
            recorded_project = snapshot.get("project_id")
            if recorded_project is not None and recorded_project != project_id:
                return EvidenceProjection("BLOCKED_SCOPE", (), (), 0)
    rows = package.get("evidence")
    if not isinstance(rows, list) or len(rows) > 2000:
        return EvidenceProjection("INVALID_PACKAGE", (), (), 0)
    cutoff = parse_utc(as_of_utc)
    by_id: dict[str, list[ReviewReceipt]] = defaultdict(list)
    for receipt in review_receipts:
        if isinstance(receipt, ReviewReceipt):
            by_id[receipt.evidence_id].append(receipt)
    counts = Counter(
        str(row.get("evidence_id")) for row in rows
        if isinstance(row, dict) and isinstance(row.get("evidence_id"), str)
    )
    accepted: list[EvidenceRecord] = []
    quarantined: list[str] = []
    for row in rows:
        evidence_id = row.get("evidence_id") if isinstance(row, dict) else None
        safe_id = evidence_id if isinstance(evidence_id, str) else ""
        receipt_list = by_id.get(safe_id, [])
        if (
            not isinstance(row, dict)
            or not safe_id
            or counts[safe_id] != 1
            or len(receipt_list) != 1
        ):
            quarantined.append(safe_id)
            continue
        receipt = receipt_list[0]
        source = row.get("source")
        if (
            not isinstance(source, dict)
            or source.get("source_id") != receipt.source_id
            or receipt.project_id != project_id
            or receipt.receipt_id not in trusted_receipt_ids
            or not _receipt_valid(receipt, cutoff=cutoff)
        ):
            quarantined.append(safe_id)
            continue
        ranking = row.get("ranking")
        score = ranking.get("score") if isinstance(ranking, dict) else None
        rank = row.get("rank")
        if score is not None and (type(score) not in (int, float) or not isfinite(score)):
            quarantined.append(safe_id)
            continue
        if rank is not None and (type(rank) is not int or rank < 0):
            quarantined.append(safe_id)
            continue
        evidence = EvidenceRecord(
            evidence_id=safe_id,
            project_id=project_id,
            source_uri=receipt.source_uri,
            source_family_id=receipt.source_family_id,
            primary_source_id=receipt.primary_source_id,
            published_utc=receipt.published_utc,
            captured_utc=receipt.captured_utc,
            source_span_id=receipt.source_span_id,
            stance=receipt.stance,
            independently_adjudicated=True,
            retrieval_score=float(score) if score is not None else None,
            rank=rank,
        )
        if not _eligible(evidence, cutoff)[0]:
            quarantined.append(safe_id)
            continue
        accepted.append(evidence)
    status = (
        "PARTIAL_QUARANTINE" if accepted and quarantined
        else "READ_ONLY_PROJECTED" if accepted
        else "QUARANTINED_UNREVIEWED"
    )
    return EvidenceProjection(status, tuple(accepted), tuple(quarantined), len(quarantined))