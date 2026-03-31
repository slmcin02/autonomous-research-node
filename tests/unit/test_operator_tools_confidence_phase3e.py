from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


def test_confidence_status_command_reports_tiers_and_continuation(tmp_path: Path) -> None:
    artifacts_dir = tmp_path / "artifacts"
    run_id = "run_conf"
    run_dir = artifacts_dir / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    (artifacts_dir / "run_registry.json").write_text(
        json.dumps({"runs": [{"run_id": run_id}]}, indent=2), encoding="utf-8"
    )
    (run_dir / "confidence_assessment_report.json").write_text(
        json.dumps(
            {
                "run_id": run_id,
                "confidence_ladder": [
                    "proven",
                    "strongly_supported",
                    "moderately_supported",
                    "speculative",
                    "contradicted",
                    "insufficient_evidence",
                ],
                "claims": [
                    {"claim_id": "c1", "confidence_tier": "strongly_supported"},
                    {"claim_id": "c2", "confidence_tier": "weakly_supported"},
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (run_dir / "research_continuation_decision.json").write_text(
        json.dumps(
            {
                "run_id": run_id,
                "claims": [
                    {
                        "claim_id": "c1",
                        "continue_research": True,
                        "require_stronger_verification": False,
                        "flag_adversarial_followup": False,
                        "recommended_next_action": "promote_to_high_confidence_tracking",
                    },
                    {
                        "claim_id": "c2",
                        "continue_research": True,
                        "require_stronger_verification": True,
                        "flag_adversarial_followup": True,
                        "recommended_next_action": "require_stronger_verification_before_promotion",
                    },
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (run_dir / "cross_domain_synthesis_report.json").write_text(
        json.dumps(
            {
                "run_id": run_id,
                "claims": [
                    {"claim_id": "c1", "confidence_classification": "high_confidence_support"},
                    {"claim_id": "c2", "confidence_classification": "only_suggestive"},
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    cmd = [sys.executable, "scripts/operator_tools.py", "confidence-status", "--artifacts-dir", str(artifacts_dir)]
    completed = subprocess.run(cmd, capture_output=True, text=True, check=False)

    assert completed.returncode == 0, completed.stderr
    payload = json.loads(completed.stdout)
    assert payload["ok"] is True
    assert payload["run_id"] == run_id
    assert payload["confidence_ladder"] == [
        "proven",
        "strongly_supported",
        "moderately_supported",
        "speculative",
        "contradicted",
        "insufficient_evidence",
    ]
    assert payload["confidence_tier_counts"]["moderately_supported"] == 1
    assert payload["strongly_supported_claim_ids"] == ["c1"]
    assert payload["speculative_claim_ids"] == []
    assert payload["continuation_summary"]["require_stronger_verification_count"] == 1
    assert Path(payload["summary_artifact_path"]).exists()
