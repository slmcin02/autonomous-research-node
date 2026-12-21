"""Bounded STDIN-only connection-discovery interface; proposals, never actions.

The caller MUST enforce authorization before assigning --allow-project.
This interface intentionally has no network, filesystem writes, queue,
background agent or model-deployment capabilities.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, fields
from hashlib import sha256
from math import isfinite

from services.orchestrator.connection_discovery import (
    ClaimAssessment,
    ConnectionEdge,
    DiscoveryCycle,
    EvidenceRecord,
    ResearchBudget,
    assess_claim,
    parse_utc,
    run_bounded_discovery,
)

MAX_REQUEST_BYTES = 512 * 1024
MAX_RECORDS = 2000
REQUEST_KEYS = frozenset({
    "schema_version", "claim_id", "project_id", "evidence", "edges",
    "max_candidates", "max_experiment_proposals",
})
EVIDENCE_KEYS = frozenset(f.name for f in fields(EvidenceRecord))
EDGE_KEYS = frozenset(f.name for f in fields(ConnectionEdge))
EVIDENCE_STRINGS = (
    "evidence_id", "project_id", "source_uri", "source_span_id", "stance",
)
EVIDENCE_OPTIONAL_STRINGS = (
    "source_family_id", "primary_source_id", "published_utc", "captured_utc",
    "valid_from_utc", "valid_until_utc",
)
EDGE_STRINGS = (
    "edge_id", "project_id", "subject_id", "object_id", "predicate",
    "created_utc",
)
EDGE_OPTIONAL_STRINGS = ("valid_until_utc",)


def _unique_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_json_key")
        result[key] = value
    return result


def parse_request_bytes(raw: bytes) -> dict[str, object]:
    """Reject oversized, duplicate-key or nonstandard JSON before evaluation."""
    if len(raw) > MAX_REQUEST_BYTES:
        raise ValueError("input_too_large")
    try:
        data = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_unique_pairs,
            parse_constant=lambda unused: (_ for _ in ()).throw(ValueError("nonfinite_json")),
        )
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("invalid_json") from exc
    if not isinstance(data, dict):
        raise ValueError("request_must_be_object")
    return data


def _text(row: dict[str, object], keys: tuple[str, ...], *, optional: bool = False) -> None:
    for key in keys:
        value = row.get(key)
        if value is None and optional:
            continue
        if not isinstance(value, str) or not value.strip() or len(value) > 4096:
            raise ValueError("invalid_" + key)


def _validate_record(row: object, *, evidence: bool) -> EvidenceRecord | ConnectionEdge:
    if not isinstance(row, dict):
        raise ValueError("record_must_be_object")
    allowed = EVIDENCE_KEYS if evidence else EDGE_KEYS
    if set(row) - allowed:
        raise ValueError("unknown_record_fields")
    _text(row, EVIDENCE_STRINGS if evidence else EDGE_STRINGS)
    _text(row, EVIDENCE_OPTIONAL_STRINGS if evidence else EDGE_OPTIONAL_STRINGS, optional=True)
    if evidence:
        if type(row.get("independently_adjudicated")) is not bool:
            raise ValueError("invalid_independently_adjudicated")
        if "revoked" in row and type(row["revoked"]) is not bool:
            raise ValueError("invalid_revoked")
        if "retrieval_score" in row and row["retrieval_score"] is not None:
            score = row["retrieval_score"]
            if type(score) not in (int, float) or not isfinite(score):
                raise ValueError("invalid_retrieval_score")
        if "rank" in row and row["rank"] is not None:
            if type(row["rank"]) is not int or row["rank"] < 0:
                raise ValueError("invalid_rank")
        try:
            return EvidenceRecord(**row)
        except TypeError as exc:
            raise ValueError("invalid_evidence_contract") from exc
    if "revoked" in row and type(row["revoked"]) is not bool:
        raise ValueError("invalid_revoked")
    ids = row.get("evidence_ids")
    if not isinstance(ids, list) or not ids or len(ids) > MAX_RECORDS:
        raise ValueError("invalid_evidence_ids")
    if any(not isinstance(item, str) or not item or len(item) > 4096 for item in ids):
        raise ValueError("invalid_evidence_ids")
    clean = dict(row)
    clean["evidence_ids"] = tuple(ids)
    try:
        return ConnectionEdge(**clean)
    except TypeError as exc:
        raise ValueError("invalid_edge_contract") from exc


def evaluate_request(
    payload: dict[str, object], *, as_of_utc: str,
    allowed_projects: frozenset[str],
) -> dict[str, object]:
    """Turn a trusted-scope JSON packet into *provisional* evidence proposals."""
    if not isinstance(payload, dict) or set(payload) - REQUEST_KEYS:
        raise ValueError("unknown_request_fields")
    if payload.get("schema_version") != "connection-cycle-request-v1":
        raise ValueError("unsupported_schema")
    if not allowed_projects or len(allowed_projects) > 128:
        raise ValueError("invalid_scope")
    if any(not isinstance(p, str) or not p or len(p) > 128 for p in allowed_projects):
        raise ValueError("invalid_scope")
    cutoff = parse_utc(as_of_utc).isoformat()
    project_id = payload.get("project_id")
    claim_id = payload.get("claim_id")
    if not isinstance(project_id, str) or not project_id:
        raise ValueError("project_id_required")
    if claim_id is not None and (not isinstance(claim_id, str) or not claim_id):
        raise ValueError("invalid_claim_id")
    evidence_raw, edges_raw = payload.get("evidence"), payload.get("edges")
    if not isinstance(evidence_raw, list) or not isinstance(edges_raw, list):
        raise ValueError("records_must_be_lists")
    if len(evidence_raw) > MAX_RECORDS or len(edges_raw) > MAX_RECORDS:
        raise ValueError("too_many_records")
    evidence = [_validate_record(row, evidence=True) for row in evidence_raw]
    edges = [_validate_record(row, evidence=False) for row in edges_raw]
    candidate_limit = payload.get("max_candidates", 20)
    experiment_limit = payload.get("max_experiment_proposals", 10)
    if type(candidate_limit) is not int or type(experiment_limit) is not int:
        raise ValueError("invalid_budget_type")
    budget = ResearchBudget(candidate_limit, experiment_limit)
    # This is a single-project request, even if the trusted caller can
    # access several projects. Never promote another project's graph under
    # this request's project ID.
    wrong_scope = (
        project_id not in allowed_projects
        or any(item.project_id != project_id for item in evidence)
        or any(item.project_id != project_id for item in edges)
    )
    if wrong_scope:
        claim = (
            ClaimAssessment(
                claim_id, project_id, "BLOCKED_SCOPE", 0, 0, 0, 0, 0, 0,
                None, False, ("cross_project_record_denied",),
            )
            if claim_id is not None else None
        )
        cycle = DiscoveryCycle((), (), status="BLOCKED_SCOPE")
    else:
        claim = (
            assess_claim(
                claim_id, project_id, evidence,
                as_of_utc=cutoff, allowed_projects=allowed_projects,
            )
            if claim_id is not None else None
        )
        cycle = run_bounded_discovery(
            evidence, edges, as_of_utc=cutoff,
            allowed_projects=allowed_projects, budget=budget,
        )
    input_json = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return {
        "schema_version": "connection-cycle-result-v1",
        "status": cycle.status,
        "claim": asdict(claim) if claim else None,
        "connection_candidates": [asdict(x) for x in cycle.candidates],
        "experiment_proposals": [asdict(x) for x in cycle.experiments],
        "input_sha256": sha256(input_json.encode("utf-8")).hexdigest(),
        "as_of_utc": cutoff,
        "authorized_scope_claim": sorted(allowed_projects),
        "mutations_performed": 0,
        "auto_deployed": False,
        "scope_requires_upstream_auth": True,
    }


def main(argv: list[str] | None = None) -> int:
    cli = argparse.ArgumentParser(description="Read-only connection research from JSON stdin")
    cli.add_argument("--as-of-utc", required=True)
    cli.add_argument("--allow-project", action="append", required=True)
    args = cli.parse_args(argv)
    try:
        payload = parse_request_bytes(sys.stdin.buffer.read(MAX_REQUEST_BYTES + 1))
        result = evaluate_request(
            payload, as_of_utc=args.as_of_utc,
            allowed_projects=frozenset(args.allow_project),
        )
    except (ValueError, TypeError):
        sys.stdout.write('{"status":"REJECTED_INVALID_REQUEST","auto_deployed":false}\n')
        return 2
    sys.stdout.write(json.dumps(result, sort_keys=True, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())