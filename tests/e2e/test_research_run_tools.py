from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path


def _run_cycle(tmp_path: Path, query: str, project_id: str) -> dict:
    env = os.environ.copy()
    env["ARN_ARTIFACTS_DIR"] = str(tmp_path / "artifacts")
    env["ARN_USE_REAL_EMBEDDINGS"] = "false"
    env["ARN_USE_REAL_RERANK"] = "false"
    env["ARN_MEM0_ENABLED"] = "false"
    env["ARN_LANGFUSE_ENABLED"] = "false"
    env["ARN_DUCKDB_PATH"] = str(tmp_path / "research.duckdb")
    env["ARN_LANCE_PATH"] = str(tmp_path / "lancedb")
    result = subprocess.run(
        [sys.executable, "scripts/run_research_cycle.py", "--query", query, "--project-id", project_id],
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )
    assert result.returncode == 0, result.stderr[-6000:]
    return json.loads(result.stdout)


def test_validate_and_compare_run_scripts(tmp_path: Path) -> None:
    left = _run_cycle(tmp_path, "What effect does treatment cause on outcomes?", "compare-left")
    right = _run_cycle(tmp_path, "What effect does treatment cause on outcomes?", "compare-right")

    validate = subprocess.run(
        [sys.executable, "scripts/validate_run_artifacts.py", "--run-id", left["run_id"], "--artifacts-dir", str(tmp_path / "artifacts")],
        check=True,
        capture_output=True,
        text=True,
    )
    validate_payload = json.loads(validate.stdout)
    assert validate_payload["ok"] is True
    assert validate_payload["artifact_count"] >= 30

    inspect_ranked = subprocess.run(
        [
            sys.executable,
            "scripts/inspect_ranked_hypotheses.py",
            "--run-id",
            left["run_id"],
            "--artifacts-dir",
            str(tmp_path / "artifacts"),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    inspect_payload = json.loads(inspect_ranked.stdout)
    assert inspect_payload["run_id"] == left["run_id"]
    assert inspect_payload["selected_hypothesis_id"]
    assert inspect_payload["hypothesis_count"] >= 1

    compare = subprocess.run(
        [
            sys.executable,
            "scripts/compare_research_runs.py",
            "--left-run-id",
            left["run_id"],
            "--right-run-id",
            right["run_id"],
            "--artifacts-dir",
            str(tmp_path / "artifacts"),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    compare_payload = json.loads(compare.stdout)
    assert "changed_artifacts" in compare_payload
    assert "highlights" in compare_payload
    assert "benchmark_bundle_compare" in compare_payload
