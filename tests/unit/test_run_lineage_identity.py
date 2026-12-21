"""Independent research-run identity, project isolation, and honest continuation status."""

import json

from services.api.routes import runs
from services.orchestrator.cross_run_memory import load_prior_run_memory_snapshots
from services.orchestrator.operator_control import build_resumability_report
from services.orchestrator.state import RunRequest


def test_same_query_runs_do_not_overwrite_previous_archive(monkeypatch):
    class _Stub:
        def run(self, state):
            return state

    monkeypatch.setattr(runs, "orchestrator", _Stub())
    monkeypatch.setattr(runs, "run_store", {})
    request = RunRequest(query="What effect does X have?", project_id="p")
    first = runs.create_run(request)
    second = runs.create_run(request)
    assert first["run_id"] != second["run_id"]
    assert first["run_id"] in runs.run_store
    assert second["run_id"] in runs.run_store


def test_explicit_prior_run_id_cannot_cross_project_scope(tmp_path):
    d = tmp_path / "runs" / "private-run"
    d.mkdir(parents=True)
    (d / "cross_run_memory_snapshot.json").write_text(
        json.dumps({"run_id": "private-run", "query": "topic", "project_id": "PRIVATE"}),
        encoding="utf-8",
    )
    result = load_prior_run_memory_snapshots(
        artifacts_dir=str(tmp_path), query="topic", project_id="PUBLIC",
        bootstrap_limit=3, explicit_run_ids=["private-run"],
    )
    assert result == []


def test_mismatched_prior_run_snapshot_identity_is_not_overridden(tmp_path):
    d = tmp_path / "runs" / "actual-folder"
    d.mkdir(parents=True)
    (d / "cross_run_memory_snapshot.json").write_text(
        json.dumps({"run_id": "impersonated-run", "query": "topic", "project_id": "PUBLIC"}),
        encoding="utf-8",
    )
    result = load_prior_run_memory_snapshots(
        artifacts_dir=str(tmp_path), query="topic", project_id="PUBLIC",
        bootstrap_limit=3, explicit_run_ids=["actual-folder"],
    )
    assert result == []


def test_continuation_pointer_without_reused_artifact_is_not_resumable():
    report = build_resumability_report(
        run_id="child", artifact_schema_version="v1",
        continuation_source_run_id="missing-parent",
        resumed_stages=[], skipped_stages=[], reused_artifacts=[],
        continuation_rationale="unverified parent",
    )
    assert report["resumable"] is False

def test_default_scope_does_not_import_named_project(tmp_path):
    d = tmp_path / "runs" / "private-run"
    d.mkdir(parents=True)
    (d / "cross_run_memory_snapshot.json").write_text(
        json.dumps({"run_id": "private-run", "query": "topic", "project_id": "PRIVATE"}),
        encoding="utf-8",
    )
    result = load_prior_run_memory_snapshots(
        artifacts_dir=str(tmp_path), query="topic", project_id=None,
        bootstrap_limit=3, explicit_run_ids=["private-run"],
    )
    assert result == []


def test_explicit_continuation_is_in_bootstrap_allowlist(monkeypatch):
    class _Stub:
        def run(self, state):
            return state

    monkeypatch.setattr(runs, "orchestrator", _Stub())
    monkeypatch.setattr(runs, "run_store", {})
    result = runs.create_run(
        RunRequest(query="topic", project_id="p", continue_from_run_id="parent",
                   prior_run_ids=["other"], bootstrap_limit=1)
    )
    state = runs.run_store[result["run_id"]]
    assert state["bootstrap_prior_run_ids"][0] == "parent"
    assert state["continuation_source_run_id"] == "parent"


def test_explicit_parent_is_not_displaced_by_lexical_sort(tmp_path):
    for run_id in ("a-other", "z-parent"):
        d = tmp_path / "runs" / run_id
        d.mkdir(parents=True)
        (d / "cross_run_memory_snapshot.json").write_text(
            json.dumps({"run_id": run_id, "query": "topic", "project_id": "p"}),
            encoding="utf-8",
        )
    result = load_prior_run_memory_snapshots(
        artifacts_dir=str(tmp_path), query="topic", project_id="p",
        bootstrap_limit=1, explicit_run_ids=["z-parent", "a-other"],
    )
    assert [row["run_id"] for row in result] == ["z-parent"]
