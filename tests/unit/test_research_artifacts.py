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
                "hypotheses": {"run_id": "run_a", "hypotheses": []},
                "evidence_package": {"run_id": "run_a", "evidence": []},
                "synthesis": {"run_id": "run_a", "findings": []},
                "critique": {"run_id": "run_a"},
                "final_result": {"run_id": "run_a", "claims": []},
                "run_summary": {"run_id": "run_a", "artifact_paths": {}},
            }
        )


def test_cross_artifact_reference_mismatch_fails_validation() -> None:
    with pytest.raises(ValueError, match="unknown evidence_id"):
        validate_or_raise(
            {
                "hypotheses": {
                    "run_id": "run_x",
                    "artifact_schema_version": "2026-03-research-quality-v2-revision",
                    "hypotheses": [
                        {
                            "hypothesis_id": "h1",
                            "statement": "statement",
                            "rationale": "rationale",
                            "status": "candidate",
                            "support_score": 0.2,
                            "confidence": 0.4,
                            "contradiction_flag": False,
                            "coverage_gap": "high",
                            "synthesis_v1": {
                                "hypothesis_id": "h1",
                                "findings": [],
                                "claims": ["v1"],
                                "open_questions": [],
                                "confidence": 0.4,
                            },
                            "critique_v1": {
                                "hypothesis_id": "h1",
                                "weaknesses": [],
                                "missing_evidence": [],
                                "contradictions": [],
                                "uncertainty_flags": [],
                                "revision_recommendations": [],
                            },
                            "synthesis_v2": {
                                "hypothesis_id": "h1",
                                "revised_claims": ["v2"],
                                "remaining_gaps": [],
                                "confidence": 0.45,
                            },
                            "revision_notes": [],
                            "revision_applied": True,
                            "revision_improved_confidence": True,
                            "revision_remaining_gaps": [],
                            "final_support_score": 0.25,
                            "final_confidence": 0.45,
                            "final_contradiction_flag": False,
                            "revision_quality_signals": {"unresolved_issues_v1": 1, "unresolved_issues_v2": 0},
                        }
                    ],
                    "ranking": [{"hypothesis_id": "h1"}],
                    "selected_hypothesis_id": "h1",
                },
                "evidence_package": {
                    "run_id": "run_x",
                    "artifact_schema_version": "2026-03-research-quality-v2-revision",
                    "retrieval_mode": "fallback",
                    "retrieval_components": {},
                    "per_hypothesis_evidence": [],
                    "evidence": [
                        {
                            "evidence_id": "e1",
                            "rank": 1,
                            "source": {"source_id": "s1", "source_type": "doc"},
                            "snippet": "snippet",
                            "inclusion_reason": "reason",
                            "ranking": {"score": 0.8},
                        }
                    ],
                },
                "synthesis": {
                    "run_id": "run_x",
                    "artifact_schema_version": "2026-03-research-quality-v2-revision",
                    "findings": [{"claim": "A", "evidence_ids": ["missing"], "confidence": 0.7}],
                    "per_hypothesis_synthesis": [],
                    "revision_stage": {"enabled": True, "per_hypothesis_revision": [{"hypothesis_id": "h1"}]},
                    "revision_quality_signals": [{"hypothesis_id": "h1", "unresolved_issues_v1": 1, "unresolved_issues_v2": 0}],
                    "claims": [{"claim_id": "c1"}],
                },
                "critique": {
                    "run_id": "run_x",
                    "artifact_schema_version": "2026-03-research-quality-v2-revision",
                    "weaknesses": [],
                    "uncertainty_flags": [],
                    "missing_evidence": [],
                    "low_confidence_claims": [],
                    "contradictions": [],
                    "per_hypothesis_critique": [],
                    "revision_rescoring": [],
                },
                "final_result": {
                    "run_id": "run_x",
                    "claims": [],
                    "run_metadata": {},
                    "selected_hypothesis_id": "h1",
                    "hypothesis_ranking": [{"hypothesis_id": "h1"}],
                    "revision_quality_signals": [],
                    "artifact_schema_versions": {
                        "hypotheses": "2026-03-research-quality-v2-revision",
                        "evidence_package": "2026-03-research-quality-v2-revision",
                        "synthesis": "2026-03-research-quality-v2-revision",
                        "critique": "2026-03-research-quality-v2-revision",
                        "final_result": "2026-03-research-quality-v2-revision",
                        "run_summary": "2026-03-research-quality-v2-revision",
                    },
                },
                "run_summary": {
                    "run_id": "run_x",
                    "artifact_paths": {
                        "evidence_package": "a",
                        "synthesis": "b",
                        "critique": "c",
                        "final_result": "d",
                        "run_summary": "e",
                    },
                    "run_metadata": {},
                    "generated_at_utc": "2026-03-26T00:00:00+00:00",
                },
            }
        )


def test_compare_runs_reports_changes() -> None:
    artifact_paths = {
        "hypotheses": "h",
        "evidence_package": "x",
        "synthesis": "y",
        "critique": "z",
        "final_result": "k",
        "run_summary": "m",
    }
    left = {
        "hypotheses": {
            "run_id": "left",
            "artifact_schema_version": "2026-03-research-quality-v2-revision",
            "selected_hypothesis_id": "h1",
            "ranking": [{"hypothesis_id": "h1", "rank": 1}],
            "hypotheses": [
                {
                    "hypothesis_id": "h1",
                    "statement": "A",
                    "rationale": "r",
                    "status": "supported",
                    "support_score": 0.8,
                    "confidence": 0.7,
                    "contradiction_flag": False,
                    "coverage_gap": "low",
                    "synthesis_v1": {
                        "hypothesis_id": "h1",
                        "findings": [],
                        "claims": ["v1"],
                        "open_questions": [],
                        "confidence": 0.7,
                    },
                    "critique_v1": {
                        "hypothesis_id": "h1",
                        "weaknesses": [],
                        "missing_evidence": [],
                        "contradictions": [],
                        "uncertainty_flags": [],
                        "revision_recommendations": [],
                    },
                    "synthesis_v2": {"hypothesis_id": "h1", "revised_claims": ["v2"], "remaining_gaps": [], "confidence": 0.75},
                    "revision_notes": [],
                    "revision_applied": True,
                    "revision_improved_confidence": True,
                    "revision_remaining_gaps": [],
                    "final_support_score": 0.82,
                    "final_confidence": 0.76,
                    "final_contradiction_flag": False,
                    "revision_quality_signals": {"unresolved_issues_v1": 1, "unresolved_issues_v2": 0},
                }
            ],
        },
        "evidence_package": {
            "run_id": "left",
            "artifact_schema_version": "2026-03-research-quality-v2-revision",
            "retrieval_mode": "fallback",
            "retrieval_components": {},
            "per_hypothesis_evidence": [],
            "evidence": [
                {
                    "evidence_id": "e1",
                    "rank": 1,
                    "source": {"source_id": "s1", "source_type": "doc"},
                    "snippet": "snippet",
                    "inclusion_reason": "reason",
                    "ranking": {"score": 0.9},
                }
            ],
        },
        "synthesis": {
            "run_id": "left",
            "artifact_schema_version": "2026-03-research-quality-v2-revision",
            "findings": [{"claim": "A", "evidence_ids": ["e1"], "confidence": 0.7}],
            "per_hypothesis_synthesis": [],
            "revision_stage": {"enabled": True, "per_hypothesis_revision": [{"hypothesis_id": "h1"}]},
            "revision_quality_signals": [{"hypothesis_id": "h1", "unresolved_issues_v1": 1, "unresolved_issues_v2": 0}],
            "claims": [{"claim_id": "c1"}],
        },
        "critique": {
            "run_id": "left",
            "artifact_schema_version": "2026-03-research-quality-v2-revision",
            "weaknesses": [],
            "uncertainty_flags": [],
            "missing_evidence": [],
            "low_confidence_claims": [],
            "contradictions": [],
            "per_hypothesis_critique": [],
            "revision_rescoring": [],
        },
        "final_result": {
            "run_id": "left",
            "claims": [],
            "run_metadata": {},
            "selected_hypothesis_id": "h1",
            "hypothesis_ranking": [{"hypothesis_id": "h1"}],
            "revision_quality_signals": [],
            "artifact_schema_versions": {},
        },
        "run_summary": {"run_id": "left", "artifact_paths": artifact_paths, "run_metadata": {}, "generated_at_utc": "t"},
    }
    right = {
        **left,
        "synthesis": {
            "run_id": "right",
            "artifact_schema_version": "2026-03-research-quality-v2-revision",
            "findings": [{"claim": "B", "evidence_ids": ["e1"], "confidence": 0.6}],
            "per_hypothesis_synthesis": [],
            "revision_stage": {"enabled": True, "per_hypothesis_revision": [{"hypothesis_id": "h1"}]},
            "revision_quality_signals": [{"hypothesis_id": "h1", "unresolved_issues_v1": 0, "unresolved_issues_v2": 0}],
            "claims": [{"claim_id": "c1"}],
        },
    }
    report = compare_runs_payload(left, right)
    assert "synthesis" in report["changed_artifacts"]
    assert not report["is_identical"]
    assert report["highlights"]["synthesis"]["claim_changed"] is True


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
    assert run_metadata.get("query_snapshot", {}).get("query_fingerprint")
    assert run_metadata.get("config_fingerprint")
    assert run_metadata.get("run_fingerprint")
