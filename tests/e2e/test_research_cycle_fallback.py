from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path


def test_full_fallback_research_cycle_emits_artifacts(tmp_path: Path):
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
            "What effect does treatment cause on outcomes?",
            "--project-id",
            "e2e-fallback",
        ],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )

    payload = json.loads(result.stdout)
    run_id = payload["run_id"]
    assert run_id

    artifact_paths = payload["artifact_paths"]
    required = {
        "hypotheses",
        "evidence_package",
        "synthesis",
        "critique",
        "evidence_gap_records",
        "followup_retrieval_results",
        "challenger_retrieval_results",
        "readjudication_deltas",
        "cross_run_memory_snapshot",
        "reused_prior_run_items",
        "carryover_unresolved_items",
        "cross_run_delta_summary",
        "research_agenda",
        "agenda_items",
        "agenda_priority_scores",
        "program_summary",
        "persistent_carryover_items",
        "top_priority_action_queue",
        "mode_capability_manifest",
        "adapter_contract_results",
        "structural_parity_report",
        "mode_quality_delta_report",
        "real_mode_readiness_report",
        "benchmark_corpus_manifest",
        "benchmark_results",
        "acceptance_gate_results",
        "promotion_decision_report",
        "trust_signal_summary",
        "final_result",
        "run_summary",
    }
    assert required.issubset(set(artifact_paths.keys()))

    for path in artifact_paths.values():
        assert Path(path).exists(), f"missing artifact {path}"

    run_summary = json.loads(Path(artifact_paths["run_summary"]).read_text(encoding="utf-8"))
    assert run_summary["run_id"] == run_id
    assert run_summary["evidence_count"] >= 1
    assert run_summary["hypothesis_count"] >= 1
    assert run_summary["selected_hypothesis_id"]
    assert "archivist" in run_summary["node_progress"]
    assert run_summary.get("epistemic_scorecard", {}).get("selected_hypothesis_id")

    final_result = json.loads(Path(artifact_paths["final_result"]).read_text(encoding="utf-8"))
    carryover = json.loads(Path(artifact_paths["carryover_unresolved_items"]).read_text(encoding="utf-8"))
    delta = json.loads(Path(artifact_paths["cross_run_delta_summary"]).read_text(encoding="utf-8"))
    agenda = json.loads(Path(artifact_paths["research_agenda"]).read_text(encoding="utf-8"))
    queue = json.loads(Path(artifact_paths["top_priority_action_queue"]).read_text(encoding="utf-8"))
    promotion = json.loads(Path(artifact_paths["promotion_decision_report"]).read_text(encoding="utf-8"))
    lifecycle = json.loads(Path(artifact_paths["lifecycle_transition_log"]).read_text(encoding="utf-8"))
    resumability = json.loads(Path(artifact_paths["resumability_report"]).read_text(encoding="utf-8"))
    review_packet = json.loads(Path(artifact_paths["review_packet"]).read_text(encoding="utf-8"))
    promotion_execution = json.loads(Path(artifact_paths["promotion_execution_report"]).read_text(encoding="utf-8"))
    assert isinstance(final_result.get("selected_claim_ledger"), list)
    assert final_result.get("epistemic_scorecard", {}).get("selected_claim_verdicts") is not None
    assert isinstance(final_result.get("adaptive_reasoning_summary"), dict)
    assert isinstance(carryover.get("items"), list)
    assert "reused_hypotheses_count" in delta
    assert isinstance(agenda.get("agenda_item_ids"), list)
    assert isinstance(queue.get("queue"), list)
    assert promotion.get("decision")
    assert lifecycle.get("current_state")
    assert isinstance(resumability.get("reused_artifacts"), list)
    assert review_packet.get("review_status")
    assert promotion_execution.get("execution_status")
