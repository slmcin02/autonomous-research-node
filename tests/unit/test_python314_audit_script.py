from __future__ import annotations

import json
from pathlib import Path

from scripts import python314_audit


def test_build_report_tracks_optional_group_statuses(monkeypatch, tmp_path):
    output_path = tmp_path / "python314-audit-report.json"

    def _fake_run(command: str, output_path: Path):
        output_path.write_text("ok")
        if ".[retrieval]" in command:
            return python314_audit.CommandResult(command, 1, "fail", str(output_path))
        return python314_audit.CommandResult(command, 0, "pass", str(output_path))

    monkeypatch.setattr(python314_audit, "_run_command", _fake_run)
    monkeypatch.setattr(
        python314_audit,
        "_classify_dependency",
        lambda name: {
            "name": name,
            "installed": True,
            "version": "1.0.0",
            "requires_python": ">=3.14",
            "classification": "confirmed_good",
            "reason": "ok",
        },
    )
    monkeypatch.setattr(python314_audit, "_extract_failing_package", lambda _: "sentence-transformers")

    report = python314_audit.build_report(
        Path.cwd(),
        output_path,
        extras=["retrieval", "graph"],
        skip_core_checks=True,
    )

    retrieval = report["optional_extras_audit"]["results"]["retrieval"]
    graph = report["optional_extras_audit"]["results"]["graph"]

    assert retrieval["status"] == "blocked"
    assert retrieval["failing_package"] == "sentence-transformers"
    assert graph["status"] == "confirmed_good"
    assert report["promotion_recommendation"] == "keep_python_3_13"


def test_build_report_recommendation_can_be_ready(monkeypatch, tmp_path):
    output_path = tmp_path / "python314-audit-report.json"

    def _fake_run(command: str, output_path: Path):
        output_path.write_text("ok")
        return python314_audit.CommandResult(command, 0, "pass", str(output_path))

    monkeypatch.setattr(python314_audit, "_run_command", _fake_run)
    monkeypatch.setattr(
        python314_audit,
        "_classify_dependency",
        lambda name: {
            "name": name,
            "installed": True,
            "version": "1.0.0",
            "requires_python": ">=3.14",
            "classification": "confirmed_good",
            "reason": "ok",
        },
    )

    report = python314_audit.build_report(
        Path.cwd(),
        output_path,
        extras=["graph"],
        skip_core_checks=True,
    )

    assert report["optional_extras_audit"]["summary"]["confirmed_good"] == 1
    assert report["promotion_recommendation"] == "ready_to_consider_python_3_14"

    payload = json.loads(output_path.read_text())
    assert payload["optional_extras_audit"]["results"]["graph"]["status"] == "confirmed_good"
