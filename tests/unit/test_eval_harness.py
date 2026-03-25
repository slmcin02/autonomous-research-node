from __future__ import annotations

from pathlib import Path

from scripts import eval_harness


def test_fast_eval_suite_produces_artifact(tmp_path: Path):
    result = eval_harness.run_suite(kind="fast", output_dir=tmp_path)
    assert result["summary"]["kind"] == "fast"
    assert Path(result["artifact"]).exists()
    check_names = {c["name"] for c in result["summary"]["checks"]}
    assert {"retrieval_quality", "causal_sanity", "diagnostics_modes"}.issubset(check_names)


def test_summary_renderer_handles_missing_file(tmp_path: Path):
    missing = tmp_path / "does-not-exist.json"
    assert eval_harness.render_summary(missing) == 1
