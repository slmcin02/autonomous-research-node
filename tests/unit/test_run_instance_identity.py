"""Research run instances must not overwrite earlier same-query artifacts."""

from __future__ import annotations

from services.api.routes import runs
from services.orchestrator.state import RunRequest
from services.storage.provenance import stable_id


class _IsolatedRunner:
    """Avoid retrieving or writing production artifacts in identity unit tests."""

    def run(self, state):
        return state


def test_identical_queries_get_distinct_run_ids(monkeypatch) -> None:
    records = {}
    monkeypatch.setattr(runs, "orchestrator", _IsolatedRunner())
    monkeypatch.setattr(runs, "run_store", records)
    request = RunRequest(query="Repeat research question", project_id="EARTH")

    first = runs.create_run(request)
    second = runs.create_run(request)

    assert first["run_id"].startswith("run_")
    assert second["run_id"].startswith("run_")
    assert first["run_id"] != second["run_id"]
    assert len(records) == 2
    assert records[first["run_id"]]["user_query"] == request.query
    assert records[second["run_id"]]["user_query"] == request.query


def test_continuation_keeps_prior_run_separate(monkeypatch) -> None:
    records = {}
    monkeypatch.setattr(runs, "orchestrator", _IsolatedRunner())
    monkeypatch.setattr(runs, "run_store", records)
    first = runs.create_run(RunRequest(query="Repeat question", project_id="EARTH"))
    second = runs.create_run(
        RunRequest(
            query="Repeat question", project_id="EARTH",
            prior_run_ids=[first["run_id"]],
        )
    )

    assert first["run_id"] != second["run_id"]
    assert records[second["run_id"]]["bootstrap_prior_run_ids"] == [first["run_id"]]
    assert records[second["run_id"]]["continuation_source_run_id"] == first["run_id"]
    assert first["run_id"] in records


def test_content_addressed_source_ids_stay_deterministic() -> None:
    assert stable_id("ev", "source-a:chunk-1") == stable_id("ev", "source-a:chunk-1")
    assert stable_id("ev", "source-a:chunk-1") != stable_id("ev", "source-a:chunk-2")
