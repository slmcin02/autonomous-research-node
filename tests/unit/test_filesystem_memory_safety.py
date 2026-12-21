"""Regression tests for filesystem boundaries and corrupted research memory."""
import json

import pytest

from services.api.routes.claims import get_claim
from services.orchestrator.cross_run_memory import load_prior_run_memory_snapshots


def test_claim_reader_rejects_outside_claim_directory(tmp_path, monkeypatch):
    monkeypatch.setenv("ARN_ARTIFACTS_DIR", str(tmp_path))
    (tmp_path / "claims").mkdir()
    (tmp_path / "synthetic-control.json").write_text('{"synthetic": true}', encoding="utf-8")
    assert get_claim("../synthetic-control") == {"error": "claim not found"}


def test_claim_reader_accepts_valid_claim(tmp_path, monkeypatch):
    monkeypatch.setenv("ARN_ARTIFACTS_DIR", str(tmp_path))
    claims = tmp_path / "claims"
    claims.mkdir()
    claim_id = "cl_0123456789ab"
    payload = json.dumps({"claim_id": claim_id, "statement": "synthetic"})
    (claims / f"{claim_id}.json").write_text(payload, encoding="utf-8")
    assert get_claim(claim_id) == {"claim_id": claim_id, "payload": payload}


def test_claim_reader_rejects_mismatched_identity(tmp_path, monkeypatch):
    monkeypatch.setenv("ARN_ARTIFACTS_DIR", str(tmp_path))
    claims = tmp_path / "claims"
    claims.mkdir()
    claim_id = "cl_0123456789ab"
    (claims / f"{claim_id}.json").write_text('{"claim_id":"cl_aaaaaaaaaaaa"}', encoding="utf-8")
    assert get_claim(claim_id) == {"error": "claim not found"}


@pytest.mark.parametrize("bad_payload", ["not-json", "[]", "null"])
def test_corrupt_prior_snapshot_does_not_disable_valid_memory(tmp_path, bad_payload):
    runs = tmp_path / "runs"
    for name, content in [
        ("run_000000000001", bad_payload),
        ("run_000000000002", json.dumps({
            "run_id": "run_000000000002", "query": "synthetic topic", "project_id": "fixture",
        })),
    ]:
        folder = runs / name
        folder.mkdir(parents=True)
        (folder / "cross_run_memory_snapshot.json").write_text(content, encoding="utf-8")
    result = load_prior_run_memory_snapshots(
        artifacts_dir=str(tmp_path), query="synthetic topic", project_id="fixture", bootstrap_limit=3,
    )
    assert [row["run_id"] for row in result] == ["run_000000000002"]



@pytest.mark.parametrize("malformed", [
    {"selected_hypothesis": None},
    {"hypothesis_ranking": [None]},
    {"unresolved_claims": "invalid"},
    {"stop_reasons": [{}]},
])
def test_invalid_nested_snapshot_is_excluded(tmp_path, malformed):
    folder = tmp_path / "runs" / "run_000000000003"
    folder.mkdir(parents=True)
    payload = {"run_id": folder.name, "query": "synthetic", "project_id": "fixture"}
    payload.update(malformed)
    (folder / "cross_run_memory_snapshot.json").write_text(json.dumps(payload), encoding="utf-8")
    assert load_prior_run_memory_snapshots(
        artifacts_dir=str(tmp_path), query="synthetic", project_id="fixture", bootstrap_limit=3,
    ) == []
