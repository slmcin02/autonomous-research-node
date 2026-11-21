"""Safe STDIN-only research runner acceptance: synthetic fixtures."""

import pytest

from services.orchestrator.connection_discovery_runner import (
    evaluate_request,
    parse_request_bytes,
)

NOW = "2026-11-20T20:00:00Z"
SCOPE = frozenset({"EARTH"})


def request():
    return {
        "schema_version": "connection-cycle-request-v1",
        "claim_id": "hypothesis-A",
        "project_id": "EARTH",
        "evidence": [{
            "evidence_id": "e1",
            "project_id": "EARTH",
            "source_uri": "https://example.org/study",
            "source_family_id": "study-A",
            "primary_source_id": "primary-A",
            "published_utc": "2026-11-01T00:00:00Z",
            "captured_utc": "2026-11-02T00:00:00Z",
            "source_span_id": "span-01",
            "stance": "SUPPORT",
            "independently_adjudicated": True,
        }],
        "edges": [
            {
                "edge_id": "edge1", "project_id": "EARTH",
                "subject_id": "site-A", "object_id": "star-B",
                "predicate": "MENTIONS", "evidence_ids": ["e1"],
                "created_utc": NOW,
            },
            {
                "edge_id": "edge2", "project_id": "EARTH",
                "subject_id": "star-B", "object_id": "site-C",
                "predicate": "MENTIONS", "evidence_ids": ["e1"],
                "created_utc": NOW,
            },
        ],
        "max_candidates": 2,
        "max_experiment_proposals": 2,
    }


def test_runner_proposes_deterministic_evidence_and_experiment():
    r = evaluate_request(request(), as_of_utc=NOW, allowed_projects=SCOPE)
    assert r["schema_version"] == "connection-cycle-result-v1"
    assert r["status"] == "PROPOSED_ONLY"
    assert r["claim"]["independent_support_families"] == 1
    assert len(r["connection_candidates"]) == 1
    assert len(r["experiment_proposals"]) == 1
    assert r["mutations_performed"] == 0
    assert r["auto_deployed"] is False
    assert evaluate_request(request(), as_of_utc=NOW, allowed_projects=SCOPE) == r


def test_runner_rejects_unknown_fields():
    q = request()
    q["evidence"][0]["secret_override"] = True
    with pytest.raises(ValueError):
        evaluate_request(q, as_of_utc=NOW, allowed_projects=SCOPE)


def test_runner_rejects_string_boolean():
    q = request()
    q["evidence"][0]["independently_adjudicated"] = "true"
    with pytest.raises(ValueError):
        evaluate_request(q, as_of_utc=NOW, allowed_projects=SCOPE)


def test_runner_fails_closed_for_foreign_project():
    q = request()
    q["evidence"][0]["project_id"] = "NOVA"
    r = evaluate_request(q, as_of_utc=NOW, allowed_projects=SCOPE)
    assert r["connection_candidates"] == []
    assert r["claim"]["status"] == "BLOCKED_SCOPE"


def test_payload_size_and_json_validation():
    with pytest.raises(ValueError):
        parse_request_bytes(b"x" * (512 * 1024 + 1))
    with pytest.raises(ValueError):
        parse_request_bytes(b"not json")


def test_runner_disallows_external_job_action():
    q = request()
    q["action"] = "deploy_research_agent"
    with pytest.raises(ValueError):
        evaluate_request(q, as_of_utc=NOW, allowed_projects=SCOPE)


def test_runner_refuses_unbounded_budget():
    q = request()
    q["max_candidates"] = 100_000
    with pytest.raises(ValueError):
        evaluate_request(q, as_of_utc=NOW, allowed_projects=SCOPE)

def test_multi_allowed_scope_cannot_leak_foreign_project_candidates():
    q = request()
    q["evidence"][0]["project_id"] = "NOVA"
    for edge in q["edges"]:
        edge["project_id"] = "NOVA"
    result = evaluate_request(
        q, as_of_utc=NOW, allowed_projects=frozenset({"EARTH", "NOVA"}),
    )
    assert result["status"] == "BLOCKED_SCOPE"
    assert result["connection_candidates"] == []
    assert result["experiment_proposals"] == []