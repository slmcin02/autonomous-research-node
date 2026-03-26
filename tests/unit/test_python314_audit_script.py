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
    assert retrieval["blocker_type"] == "install"
    assert retrieval["failing_step"] == "python -m pip install -e .[retrieval]"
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


def test_analyze_install_failure_flags_ecosystem_lag(tmp_path):
    log_path = tmp_path / "python314-extra-causal-install.log"
    log_path.write_text(
        "ERROR: Ignored the following versions that require a different python version: 0.14 Requires-Python >=3.9,<3.14\n"
        "ERROR: Could not find a version that satisfies the requirement dowhy>=0.12; extra == 'causal'\n"
        "ERROR: No matching distribution found for dowhy>=0.12; extra == 'causal'\n"
    )

    details = python314_audit._analyze_install_failure(
        log_path,
        ["pandas>=2.2.0", "dowhy>=0.12", "econml>=0.15.0"],
        install_command="python -m pip install -e .[causal]",
    )

    assert details["failing_package"] == "dowhy>=0.12"
    assert details["failing_package_name"] == "dowhy"
    assert details["failing_specifier"] == ">=0.12"
    assert details["failing_requirement"] == "dowhy>=0.12; extra == 'causal'"
    assert details["failing_command_step"] == "python -m pip install -e .[causal]"
    assert details["failing_resolver_step"] == "python_requires_filtering"
    assert details["resolver_rejected_versions"] == [{"version": "0.14", "requires_python": ">=3.9,<3.14"}]
    assert details["likely_cause"] == "temporary_ecosystem_lag"
    assert details["ecosystem_lag_likely"] is True
    assert details["blocker_family"] == "dowhy"
    assert details["blocker_origin"] == "temporary_ecosystem_lag"
    assert details["failing_command_or_step"] == "python -m pip install -e .[causal] [python_requires_filtering]"


def test_analyze_install_failure_detects_build_blocker(tmp_path):
    log_path = tmp_path / "python314-extra-causal-install.log"
    log_path.write_text(
        "Building wheel for scikit-learn (pyproject.toml): finished with status 'error'\n"
        "Failed building wheel for scikit-learn\n"
        "error: subprocess-exited-with-error\n"
    )

    details = python314_audit._analyze_install_failure(
        log_path,
        ["pandas>=2.2.0", "dowhy>=0.12", "econml>=0.15.0"],
        install_command="python -m pip install -e .[causal]",
    )

    assert details["failing_package"] == "scikit-learn"
    assert details["failing_resolver_step"] == "wheel_build"
    assert details["blocker_family"] == "build_runtime_incompatibility"
    assert details["failing_command_or_step"] == "python -m pip install -e .[causal] [wheel_build]"
