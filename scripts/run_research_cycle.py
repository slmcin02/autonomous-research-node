from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from services.api.routes.ingest import ingest_documents
from services.api.routes.runs import create_run, get_run
from services.orchestrator.state import IngestRequest, RunRequest

DEFAULT_TEXT = (
    "Treatment adoption improved measured outcomes in comparative studies. "
    "Secondary evidence suggests meaningful impact and causal effect under constrained conditions."
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run an end-to-end autonomous research cycle")
    parser.add_argument("--query", required=True)
    parser.add_argument("--project-id", default="fallback-research")
    parser.add_argument("--seed-doc-id", default="fallback-seed")
    parser.add_argument("--seed-title", default="Fallback Seed Evidence")
    parser.add_argument("--seed-text", default=DEFAULT_TEXT)
    parser.add_argument("--bootstrap-prior-run-ids", default="", help="Comma-separated prior run IDs to bootstrap from")
    parser.add_argument("--bootstrap-limit", type=int, default=3)
    parser.add_argument("--continue-from-run-id", default=None)
    parser.add_argument("--resume-stages", default="", help="Comma-separated stage names resumed in continuation mode")
    parser.add_argument("--continuation-rationale", default=None)
    parser.add_argument("--review-outcome", default=None)
    args = parser.parse_args()

    ingest_result = ingest_documents(
        IngestRequest(
            documents=[
                {
                    "doc_id": args.seed_doc_id,
                    "title": args.seed_title,
                    "text": args.seed_text,
                    "metadata": {"domain": "general", "seeded_by": "scripts/run_research_cycle.py", "project_id": args.project_id},
                }
            ]
        )
    )
    prior_run_ids = [item.strip() for item in args.bootstrap_prior_run_ids.split(",") if item.strip()]
    resumed_stages = [item.strip() for item in args.resume_stages.split(",") if item.strip()]
    run = create_run(
        RunRequest(
            query=args.query,
            project_id=args.project_id,
            prior_run_ids=prior_run_ids,
            bootstrap_limit=max(1, args.bootstrap_limit),
            continue_from_run_id=args.continue_from_run_id,
            resume_stages=resumed_stages,
            continuation_rationale=args.continuation_rationale,
            review_outcome=args.review_outcome,
        )
    )
    state = get_run(run["run_id"])

    payload = {
        "ingest": ingest_result,
        "run": run,
        "run_id": state.get("run_id"),
        "archive_id": state.get("archive_id"),
        "selected_hypothesis_id": state.get("selected_hypothesis_id"),
        "hypothesis_ranking": state.get("hypothesis_ranking", []),
        "node_progress": state.get("node_progress", []),
        "artifact_paths": state.get("artifact_paths", {}),
        "reused_prior_run_items": state.get("reused_prior_run_items", {}),
        "carryover_unresolved_items": state.get("carryover_unresolved_items", []),
        "lifecycle_state": state.get("lifecycle_state"),
        "promotion_execution_status": state.get("promotion_execution_status"),
    }
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
