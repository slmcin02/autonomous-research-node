from __future__ import annotations

import argparse
import json
from pathlib import Path


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect revision-stage outputs for a research run")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--artifacts-dir", default="artifacts")
    args = parser.parse_args()

    run_dir = Path(args.artifacts_dir) / "runs" / args.run_id
    hypotheses_file = run_dir / "hypotheses.json"
    synthesis_file = run_dir / "synthesis.json"
    critique_file = run_dir / "critique.json"
    final_result_file = run_dir / "final_result.json"

    required_files = [hypotheses_file, synthesis_file, critique_file, final_result_file]
    missing = [str(path) for path in required_files if not path.exists()]
    if missing:
        raise SystemExit(f"missing artifacts for revision inspection: {', '.join(missing)}")

    hypotheses = _load(hypotheses_file)
    synthesis = _load(synthesis_file)
    critique = _load(critique_file)
    final_result = _load(final_result_file)

    payload = {
        "run_id": args.run_id,
        "selected_hypothesis_id": hypotheses.get("selected_hypothesis_id"),
        "hypothesis_revision_fields": [
            {
                "hypothesis_id": hypothesis.get("hypothesis_id"),
                "revision_applied": hypothesis.get("revision_applied"),
                "revision_improved_confidence": hypothesis.get("revision_improved_confidence"),
                "final_support_score": hypothesis.get("final_support_score"),
                "final_confidence": hypothesis.get("final_confidence"),
                "final_contradiction_flag": hypothesis.get("final_contradiction_flag"),
                "revision_remaining_gaps": hypothesis.get("revision_remaining_gaps", []),
            }
            for hypothesis in hypotheses.get("hypotheses", [])
        ],
        "revision_stage": synthesis.get("revision_stage", {}),
        "revision_quality_signals": synthesis.get("revision_quality_signals", []),
        "revision_rescoring": critique.get("revision_rescoring", []),
        "ranking": final_result.get("hypothesis_ranking", []),
    }

    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
