"""Completed runs must remain readable after the process cache disappears."""

from services.api.routes import runs
from services.api.routes.ingest import ingest_documents
from services.orchestrator.state import IngestRequest, RunRequest


def test_completed_run_remains_readable_after_process_cache_loss():
    ingest_documents(IngestRequest(documents=[{
        "doc_id": "durable-restart-synthetic",
        "title": "Synthetic restart fixture",
        "text": "A synthetic control observation concerns treatment and outcomes.",
        "metadata": {"domain": "general", "synthetic": True, "project_id": "restart-fixture"},
    }]))
    response = runs.create_run(RunRequest(query="What effect does treatment have?", project_id="restart-fixture"))
    run_id = response["run_id"]
    original = runs.get_run(run_id)
    assert original["archive_id"]
    assert "archivist" in original["node_progress"]
    runs.run_store.pop(run_id)
    assert runs.get_run(run_id) == original


def test_legacy_archive_requires_matching_run_identity(tmp_path, monkeypatch):
    import json

    monkeypatch.setenv("ARN_ARTIFACTS_DIR", str(tmp_path))
    run_id = "run_0123456789ab"
    directory = tmp_path / "runs" / run_id
    directory.mkdir(parents=True)
    (directory / "run_summary.json").write_text(
        json.dumps({"run_id": "run_aaaaaaaaaaaa", "archive_id": "arc_wrong"}),
        encoding="utf-8",
    )
    assert runs.get_run(run_id) == {"error": "run archive identity mismatch"}


def test_legacy_archive_without_full_state_is_explicit(tmp_path, monkeypatch):
    import json

    monkeypatch.setenv("ARN_ARTIFACTS_DIR", str(tmp_path))
    run_id = "run_0123456789ab"
    directory = tmp_path / "runs" / run_id
    directory.mkdir(parents=True)
    (directory / "run_summary.json").write_text(
        json.dumps({"run_id": run_id, "archive_id": "arc_legacy"}),
        encoding="utf-8",
    )
    assert runs.get_run(run_id) == {
        "error": "full run state not persisted", "archived_summary_available": True,
    }


def test_corrupt_persisted_run_fails_closed(tmp_path, monkeypatch):
    import json

    monkeypatch.setenv("ARN_ARTIFACTS_DIR", str(tmp_path))
    run_id = "run_0123456789ab"
    directory = tmp_path / "runs" / run_id
    directory.mkdir(parents=True)
    (directory / "run_summary.json").write_text(
        json.dumps({"run_id": run_id, "archive_id": "arc_expected"}),
        encoding="utf-8",
    )
    state = directory / "run_state.json"
    state.write_text("{invalid json", encoding="utf-8")
    assert runs.get_run(run_id) == {"error": "run archive unreadable"}
    state.write_text(
        json.dumps({"run_id": run_id, "archive_id": "arc_other"}),
        encoding="utf-8",
    )
    assert runs.get_run(run_id) == {"error": "run archive identity mismatch"}
