from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path


def test_inspect_revision_outputs_script(tmp_path: Path) -> None:
    env = os.environ.copy()
    env["ARN_ARTIFACTS_DIR"] = str(tmp_path / "artifacts")
    env["ARN_USE_REAL_EMBEDDINGS"] = "false"
    env["ARN_USE_REAL_RERANK"] = "false"
    env["ARN_MEM0_ENABLED"] = "false"
    env["ARN_LANGFUSE_ENABLED"] = "false"
    env["ARN_DUCKDB_PATH"] = str(tmp_path / "research.duckdb")
    env["ARN_LANCE_PATH"] = str(tmp_path / "lancedb")

    run_result = subprocess.run(
        [
            sys.executable,
            "scripts/run_research_cycle.py",
            "--query",
            "What is the causal impact of treatment on outcomes?",
            "--project-id",
            "revision-script-test",
        ],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )
    run_payload = json.loads(run_result.stdout)

    inspect_result = subprocess.run(
        [
            sys.executable,
            "scripts/inspect_revision_outputs.py",
            "--run-id",
            run_payload["run_id"],
            "--artifacts-dir",
            str(tmp_path / "artifacts"),
        ],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )
    inspect_payload = json.loads(inspect_result.stdout)
    assert inspect_payload["run_id"] == run_payload["run_id"]
    assert isinstance(inspect_payload["revision_quality_signals"], list)
    assert inspect_payload["revision_stage"].get("enabled") is True
