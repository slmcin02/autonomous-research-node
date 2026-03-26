from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from services.orchestrator.research_artifacts import compare_runs_payload, validate_or_raise


def test_incomplete_artifact_bundle_fails_validation() -> None:
    with pytest.raises(ValueError, match="Malformed run artifacts"):
        validate_or_raise(
            {
                "evidence_package": {"run_id": "run_a", "evidence": []},
                "synthesis": {"run_id": "run_a", "findings": []},
                "critique": {"run_id": "run_a"},
                "final_result": {"run_id": "run_a", "claims": []},
                "run_summary": {"run_id": "run_a", "artifact_paths": {}},
            }
        )


def test_compare_runs_reports_changes() -> None:
    artifact_paths = {
        "evidence_package": "x",
        "synthesis": "y",
        "critique": "z",
        "final_result": "k",
        "run_summary": "m",
    }
    left = {
        "evidence_package": {"run_id": "left", "evidence": [{"evidence_id": "e1"}]},
        "synthesis": {"run_id": "left", "findings": [{"claim": "A", "evidence_ids": ["e1"]}]},
        "critique": {"run_id": "left", "weaknesses": [], "uncertainty_flags": [], "missing_evidence": []},
        "final_result": {"run_id": "left", "claims": [], "run_metadata": {}},
        "run_summary": {"run_id": "left", "artifact_paths": artifact_paths, "run_metadata": {}},
    }
    right = {**left, "synthesis": {"run_id": "right", "findings": [{"claim": "B", "evidence_ids": ["e1"]}]}}
    report = compare_runs_payload(left, right)
    assert "synthesis" in report["changed_artifacts"]
    assert not report["is_identical"]


def test_run_summary_includes_reproducibility_metadata(tmp_path: Path) -> None:
    env = os.environ.copy()
    env["ARN_ARTIFACTS_DIR"] = str(tmp_path / "artifacts")
    env["ARN_USE_REAL_EMBEDDINGS"] = "false"
    env["ARN_USE_REAL_RERANK"] = "false"
    env["ARN_MEM0_ENABLED"] = "false"
    env["ARN_LANGFUSE_ENABLED"] = "false"
    env["ARN_DUCKDB_PATH"] = str(tmp_path / "research.duckdb")
    env["ARN_LANCE_PATH"] = str(tmp_path / "lancedb")

    result = subprocess.run(
        [
            sys.executable,
            "scripts/run_research_cycle.py",
            "--query",
            "What is the causal impact of treatment on outcomes?",
            "--project-id",
            "metadata-test",
        ],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )
    payload = json.loads(result.stdout)
    run_summary_path = Path(payload["artifact_paths"]["run_summary"])
    summary = json.loads(run_summary_path.read_text(encoding="utf-8"))
    run_metadata = summary.get("run_metadata", {})
    assert run_metadata.get("artifact_schema_version")
    assert run_metadata.get("mode_summary")
    assert run_metadata.get("config_snapshot")
