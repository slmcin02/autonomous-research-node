from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from services.orchestrator.cross_run_memory import (
    build_cross_run_delta_summary,
    build_reused_prior_run_items,
    lexical_similarity,
    load_prior_run_memory_snapshots,
    map_carryover_unresolved_items,
)


def _env(tmp_path: Path) -> dict[str, str]:
    env = os.environ.copy()
    env["ARN_ARTIFACTS_DIR"] = str(tmp_path / "artifacts")
    env["ARN_USE_REAL_EMBEDDINGS"] = "false"
    env["ARN_USE_REAL_RERANK"] = "false"
    env["ARN_MEM0_ENABLED"] = "false"
    env["ARN_LANGFUSE_ENABLED"] = "false"
    env["ARN_DUCKDB_PATH"] = str(tmp_path / "research.duckdb")
    env["ARN_LANCE_PATH"] = str(tmp_path / "lancedb")
    return env


def _run(query: str, project_id: str, env: dict[str, str], bootstrap: str = "") -> dict:
    cmd = [
        sys.executable,
        "scripts/run_research_cycle.py",
        "--query",
        query,
        "--project-id",
        project_id,
    ]
    if bootstrap:
        cmd.extend(["--bootstrap-prior-run-ids", bootstrap, "--bootstrap-limit", "2"])
    result = subprocess.run(cmd, check=False, capture_output=True, text=True, env=env)
    assert result.returncode == 0, result.stderr[-6000:]
    return json.loads(result.stdout)


def test_cross_run_snapshot_bootstrap_and_delta_artifacts(tmp_path: Path) -> None:
    env = _env(tmp_path)
    first = _run("What is the causal impact of treatment on outcomes?", "wave2g", env)
    second = _run("What is the causal impact of treatment on outcomes?", "wave2g", env, bootstrap=first["run_id"])

    run_dir = Path(env["ARN_ARTIFACTS_DIR"]) / "runs" / second["run_id"]
    reused = json.loads((run_dir / "reused_prior_run_items.json").read_text(encoding="utf-8"))
    delta = json.loads((run_dir / "cross_run_delta_summary.json").read_text(encoding="utf-8"))
    carry = json.loads((run_dir / "carryover_unresolved_items.json").read_text(encoding="utf-8"))

    assert first["run_id"] in reused.get("source_run_ids", [])
    assert "reused_hypotheses_count" in delta
    assert isinstance(carry.get("items"), list)


def test_bootstrap_snapshot_loader_is_bounded(tmp_path: Path) -> None:
    root = tmp_path / "artifacts" / "runs"
    root.mkdir(parents=True)
    for i in range(4):
        run_id = f"run_{i}"
        run_dir = root / run_id
        run_dir.mkdir()
        (run_dir / "cross_run_memory_snapshot.json").write_text(
            json.dumps(
                {
                    "run_id": run_id,
                    "query": "query alpha",
                    "project_id": "p1",
                    "selected_hypothesis": {"hypothesis_id": f"h{i}"},
                }
            ),
            encoding="utf-8",
        )
    snaps = load_prior_run_memory_snapshots(
        artifacts_dir=str(tmp_path / "artifacts"),
        query="query alpha",
        project_id="p1",
        bootstrap_limit=2,
        explicit_run_ids=None,
    )
    assert len(snaps) == 2


def test_reuse_policy_marks_rejected_and_carryover_mapping() -> None:
    snapshots = [
        {
            "run_id": "r1",
            "query": "q",
            "match": {"score": 1.0, "reason": "exact_query"},
            "selected_hypothesis": {"hypothesis_id": "h1", "statement": "A"},
            "hypothesis_ranking": [
                {"hypothesis_id": "h1", "statement": "A", "selected": True, "final_confidence": 0.8},
                {"hypothesis_id": "h2", "statement": "B", "selected": False, "final_confidence": 0.2},
            ],
            "unresolved_claims": [{"claim_id": "c1", "claim_text": "X", "verdict": "unresolved"}],
            "evidence_gaps": [],
            "useful_followup_queries": [{"query": "followup x"}],
            "challenger_queries": [{"query": "challenge x"}],
            "claim_ledger": [{"claim_id": "c1", "verdict": "unresolved"}],
            "stop_reasons": ["round_limit_reached"],
        }
    ]
    reused = build_reused_prior_run_items(snapshots=snapshots, current_query="q")
    assert any(row.get("previously_weak_or_rejected") for row in reused["seed_hypotheses"])

    carry = map_carryover_unresolved_items(
        prior_items=reused,
        selected_claim_ledger=[{"claim_id": "c-new", "claim_text": "X", "verdict": "supported"}],
        current_evidence_gaps=[],
    )
    assert carry[0]["carryover_status"] == "resolved"

    delta = build_cross_run_delta_summary(
        run_id="r2",
        reused_items=reused,
        carryover_items=carry,
        prior_snapshots=snapshots,
        selected_hypothesis_id="h1",
        selected_claim_ledger=[{"claim_id": "c-new", "verdict": "supported"}],
        current_stop_reasons=["no_meaningful_new_evidence_added"],
        current_ranking=[{"hypothesis_id": "h1", "final_confidence": 0.9}],
    )
    assert delta["resolved_carryover_claims"]


def test_lexical_similarity_sanity() -> None:
    assert lexical_similarity("causal impact of treatment", "causal impact treatment outcomes") > 0.5
