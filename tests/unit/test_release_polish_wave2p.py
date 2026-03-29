from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from tests.unit.test_research_artifacts import _valid_bundle


def _replace_run_id(value: object, run_id: str) -> object:
    if isinstance(value, dict):
        return {k: _replace_run_id(v, run_id) for k, v in value.items()}
    if isinstance(value, list):
        return [_replace_run_id(v, run_id) for v in value]
    if value == "run_x":
        return run_id
    return value


def _write_run_bundle(artifacts_dir: Path, run_id: str, bundle: dict) -> None:
    run_dir = artifacts_dir / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    patched = _replace_run_id(json.loads(json.dumps(bundle)), run_id)

    for name, payload in patched.items():
        if name in {"run_registry", "review_queue", "operator_summary"}:
            (artifacts_dir / f"{name}.json").write_text(json.dumps(payload), encoding="utf-8")
        else:
            (run_dir / f"{name}.json").write_text(json.dumps(payload), encoding="utf-8")


def test_release_smoke_matrix_and_inspection_scripts(tmp_path: Path) -> None:
    artifacts_dir = tmp_path / "artifacts"
    artifacts_dir.mkdir(parents=True, exist_ok=True)

    left = _valid_bundle()
    right = _valid_bundle()
    right["final_result"]["selected_hypothesis_id"] = "h2"

    _write_run_bundle(artifacts_dir, "run_a", left)
    _write_run_bundle(artifacts_dir, "run_b", right)

    smoke = subprocess.run(
        [
            sys.executable,
            "scripts/release_smoke_matrix.py",
            "--artifacts-dir",
            str(artifacts_dir),
            "--run-id",
            "run_a",
            "--compare-run-id",
            "run_b",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert smoke.returncode == 0, smoke.stderr

    report_path = artifacts_dir / "release" / "run_a-release-polish-report.json"
    assert report_path.exists()
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["smoke_matrix_pass_fail"]["failed"] == 0
    assert report["final_release_recommendation"] in {"go", "go_with_warnings"}

    inspect = subprocess.run(
        [
            sys.executable,
            "scripts/inspect_release_polish_report.py",
            "--report",
            str(report_path),
            "--min-recommendation",
            "go_with_warnings",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert inspect.returncode == 0, inspect.stderr
    payload = json.loads(inspect.stdout)
    assert payload["run_id"] == "run_a"


def test_release_smoke_matrix_warns_without_compare_peer(tmp_path: Path) -> None:
    artifacts_dir = tmp_path / "artifacts"
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    _write_run_bundle(artifacts_dir, "run_single", _valid_bundle())

    result = subprocess.run(
        [
            sys.executable,
            "scripts/release_smoke_matrix.py",
            "--artifacts-dir",
            str(artifacts_dir),
            "--run-id",
            "run_single",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0

    report_path = artifacts_dir / "release" / "run_single-release-polish-report.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["smoke_matrix_pass_fail"]["warnings"] >= 1
    assert any("secondary run" in row for row in report["remaining_warnings"])


def test_release_smoke_matrix_existing_run_marks_runtime_skipped(tmp_path: Path) -> None:
    artifacts_dir = tmp_path / "artifacts"
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    _write_run_bundle(artifacts_dir, "run_existing", _valid_bundle())

    result = subprocess.run(
        [
            sys.executable,
            "scripts/release_smoke_matrix.py",
            "--artifacts-dir",
            str(artifacts_dir),
            "--run-id",
            "run_existing",
            "--compare-run-id",
            "run_existing",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0

    report_path = artifacts_dir / "release" / "run_existing-release-polish-report.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    coverage = {row["workflow"]: row for row in report["smoke_matrix_coverage"]}
    assert coverage["existing_run_bundle"]["status"] == "pass"
    assert "runtime execution skipped" in coverage["existing_run_bundle"]["details"]
    assert coverage["compare_runs"]["status"] == "warn"
    assert "matches run_id" in coverage["compare_runs"]["details"]


def test_makefile_includes_final_operator_aliases() -> None:
    makefile = Path("Makefile").read_text(encoding="utf-8")
    for target in (
        "release-smoke-matrix:",
        "inspect-release-polish:",
        "run:",
        "validate:",
        "compare:",
        "benchmark:",
        "review:",
        "promote:",
        "replay:",
        "release-status:",
    ):
        assert target in makefile
    assert "SOURCE_RUN_ID=<run_id> or RUN_ID=<run_id>" in makefile
