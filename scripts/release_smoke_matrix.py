from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.append(str(Path(__file__).resolve().parents[1]))

from services.eval.benchmark_governance import (
    build_promotion_decision_report,
    build_trust_signal_summary,
    evaluate_acceptance_gates,
    evaluate_benchmark_corpus,
    load_benchmark_corpus,
)
from services.orchestrator.artifacts import write_run_artifact
from services.orchestrator.hardening import (
    build_canonical_field_map,
    build_compatibility_check_report,
    build_operator_workflow_summary,
    build_release_candidate_report,
)
from services.orchestrator.research_artifacts import compare_runs_payload, load_run_artifacts, validate_all_artifacts

DEFAULT_QUERY = "What is the causal impact of treatment on outcomes?"
DEFAULT_SEED_TEXT = (
    "Treatment adoption improved measured outcomes in comparative studies. "
    "Secondary evidence suggests meaningful impact and causal effect under constrained conditions."
)


@dataclass
class CheckResult:
    workflow: str
    status: str
    details: str

    def as_dict(self) -> dict[str, str]:
        return {"workflow": self.workflow, "status": self.status, "details": self.details}


def _run_fallback_research(project_id: str) -> str:
    # Import runtime-backed API dependencies lazily so release-smoke inspection
    # against an existing run bundle does not require opening local DuckDB state.
    from services.api.routes.ingest import ingest_documents
    from services.api.routes.runs import create_run, get_run
    from services.orchestrator.state import IngestRequest, RunRequest

    ingest_documents(
        IngestRequest(
            documents=[
                {
                    "doc_id": f"{project_id}-seed",
                    "title": "Release Smoke Seed Evidence",
                    "text": DEFAULT_SEED_TEXT,
                    "metadata": {"domain": "general", "seeded_by": "scripts/release_smoke_matrix.py"},
                }
            ]
        )
    )
    run = create_run(RunRequest(query=DEFAULT_QUERY, project_id=project_id))
    state = get_run(run["run_id"])
    return str(state.get("run_id") or run["run_id"])


def _ensure_release_candidate_artifacts(*, artifacts_dir: str, run_id: str) -> None:
    artifacts = load_run_artifacts(artifacts_dir, run_id)
    final_result = artifacts.get("final_result", {})
    schema_version = final_result.get("artifact_schema_version", "unknown")
    canonical = build_canonical_field_map(run_id=run_id, artifact_schema_version=schema_version)
    write_run_artifact(artifacts_dir, run_id, "canonical_field_map", canonical)

    artifacts = load_run_artifacts(artifacts_dir, run_id)
    compatibility = build_compatibility_check_report(
        run_id=run_id,
        artifact_schema_version=schema_version,
        artifacts=artifacts,
    )
    write_run_artifact(artifacts_dir, run_id, "compatibility_check_report", compatibility)

    workflow = build_operator_workflow_summary(
        run_id=run_id,
        artifact_schema_version=schema_version,
        lifecycle_transition_log=artifacts.get("lifecycle_transition_log", {}),
        review_packet=artifacts.get("review_packet", {}),
        promotion_execution_report=artifacts.get("promotion_execution_report", {}),
        replay_report=artifacts.get("replay_report", {}),
        release_readiness_report=artifacts.get("release_readiness_report", {}),
    )
    write_run_artifact(artifacts_dir, run_id, "operator_workflow_summary", workflow)

    release = build_release_candidate_report(
        run_id=run_id,
        artifact_schema_version=schema_version,
        release_readiness_report=artifacts.get("release_readiness_report", {}),
        compatibility_check_report=compatibility,
        operator_workflow_summary=workflow,
        benchmark_results=artifacts.get("benchmark_results", {}),
        adversarial_score_summary=artifacts.get("adversarial_score_summary", {}),
        replay_report=artifacts.get("replay_report", {}),
        canonical_field_map=canonical,
    )
    write_run_artifact(artifacts_dir, run_id, "release_candidate_report", release)


def _best_compare_run_id(*, artifacts_dir: str, run_id: str, compare_run_id: str | None) -> str | None:
    if compare_run_id:
        return compare_run_id
    registry_path = Path(artifacts_dir) / "run_registry.json"
    if not registry_path.exists():
        return None
    payload = json.loads(registry_path.read_text(encoding="utf-8"))
    for row in reversed(payload.get("runs", [])):
        row_id = row.get("run_id")
        if row_id and row_id != run_id:
            return str(row_id)
    return None


def _ensure_benchmark_governance_artifacts(*, artifacts_dir: str, run_id: str, artifacts: dict[str, Any]) -> dict[str, Any]:
    required = {"benchmark_results", "acceptance_gate_results", "promotion_decision_report", "trust_signal_summary"}
    if required.issubset(artifacts):
        return artifacts
    corpus = load_benchmark_corpus("benchmarks/corpus/phase2j_elite_benchmark_corpus.json")
    benchmark_results = evaluate_benchmark_corpus(corpus_manifest=corpus, artifacts=artifacts)
    gate_results = evaluate_acceptance_gates(artifacts=artifacts, benchmark_results=benchmark_results, artifact_validation_errors=[])
    trust = build_trust_signal_summary(artifacts=artifacts, benchmark_results=benchmark_results, gate_results=gate_results)
    promotion = build_promotion_decision_report(
        artifacts=artifacts,
        benchmark_results=benchmark_results,
        gate_results=gate_results,
        trust_signals=trust,
    )
    write_run_artifact(artifacts_dir, run_id, "benchmark_results", benchmark_results)
    write_run_artifact(artifacts_dir, run_id, "acceptance_gate_results", gate_results)
    write_run_artifact(artifacts_dir, run_id, "trust_signal_summary", trust)
    write_run_artifact(artifacts_dir, run_id, "promotion_decision_report", promotion)
    return load_run_artifacts(artifacts_dir, run_id)


def _required_artifacts_present(artifacts: dict[str, Any], names: set[str]) -> tuple[bool, list[str]]:
    missing = sorted(name for name in names if name not in artifacts)
    return (not missing, missing)


def _build_release_polish_report(
    *,
    run_id: str,
    compare_run_id: str | None,
    checks: list[CheckResult],
) -> dict[str, Any]:
    passed = sum(1 for row in checks if row.status == "pass")
    failed = sum(1 for row in checks if row.status == "fail")
    warned = sum(1 for row in checks if row.status == "warn")

    warnings = [row.details for row in checks if row.status == "warn"]
    non_blocking_cleanup_items = [
        "Consolidate overlapping make-target aliases after final GA freeze.",
        "Continue tracking Python 3.14 audit lane drift as non-blocking.",
    ]

    if failed:
        recommendation = "hold"
        readiness_note = "Release hold recommended until failed smoke checks are resolved."
    elif warned:
        recommendation = "go_with_warnings"
        readiness_note = "Operator-ready with bounded warnings; fallback-safe release path remains healthy."
    else:
        recommendation = "go"
        readiness_note = "Operator-ready and release-polish matrix is green."

    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "run_id": run_id,
        "compare_run_id": compare_run_id,
        "smoke_matrix_coverage": [row.as_dict() for row in checks],
        "smoke_matrix_pass_fail": {"passed": passed, "failed": failed, "warnings": warned},
        "remaining_warnings": warnings,
        "remaining_non_blocking_cleanup_items": non_blocking_cleanup_items,
        "final_operator_readiness_note": readiness_note,
        "final_release_recommendation": recommendation,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run bounded release smoke matrix and emit final release-polish report.")
    parser.add_argument("--artifacts-dir", default="artifacts")
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--compare-run-id", default=None)
    parser.add_argument("--project-id", default="release-smoke-wave")
    parser.add_argument("--output", default=None, help="Optional explicit output path for release-polish JSON report")
    args = parser.parse_args()

    selected_existing_run = bool(args.run_id)
    try:
        run_id = args.run_id or _run_fallback_research(args.project_id)
    except Exception as exc:  # pragma: no cover - defensive CLI fallback
        payload = {
            "run_id": None,
            "report_path": None,
            "passed": 0,
            "failed": 1,
            "warnings": 0,
            "error": f"{'existing run inspection' if selected_existing_run else 'fallback research run'} failed: {exc}",
        }
        print(json.dumps(payload, indent=2))
        return 1
    _ensure_release_candidate_artifacts(artifacts_dir=args.artifacts_dir, run_id=run_id)
    artifacts = load_run_artifacts(args.artifacts_dir, run_id)
    artifacts = _ensure_benchmark_governance_artifacts(artifacts_dir=args.artifacts_dir, run_id=run_id, artifacts=artifacts)

    checks: list[CheckResult] = []
    if selected_existing_run:
        checks.append(CheckResult("existing_run_bundle", "pass", f"run_id={run_id} (runtime execution skipped)"))
    else:
        checks.append(CheckResult("fallback_research_run", "pass", f"run_id={run_id}"))

    validation_errors = validate_all_artifacts(artifacts)
    if validation_errors:
        checks.append(CheckResult("artifact_validation", "fail", f"{len(validation_errors)} validation error(s)"))
    else:
        checks.append(CheckResult("artifact_validation", "pass", "all loaded artifacts validated"))

    compare_run_id = _best_compare_run_id(artifacts_dir=args.artifacts_dir, run_id=run_id, compare_run_id=args.compare_run_id)
    if compare_run_id:
        if compare_run_id == run_id:
            checks.append(CheckResult("compare_runs", "warn", "compare_run_id matches run_id; compare skipped"))
        else:
            compare_payload = compare_runs_payload(artifacts, load_run_artifacts(args.artifacts_dir, compare_run_id))
            checks.append(
                CheckResult(
                    "compare_runs",
                    "pass",
                    f"changed_artifacts={len(compare_payload.get('changed_artifacts', []))} vs run_id={compare_run_id}",
                )
            )
    else:
        checks.append(CheckResult("compare_runs", "warn", "no secondary run available for compare"))

    benchmark_ok, benchmark_missing = _required_artifacts_present(
        artifacts,
        {"benchmark_results", "acceptance_gate_results", "promotion_decision_report", "trust_signal_summary"},
    )
    checks.append(
        CheckResult(
            "benchmark_governance",
            "pass" if benchmark_ok else "fail",
            "benchmark governance artifacts present" if benchmark_ok else f"missing={benchmark_missing}",
        )
    )

    experiment_ok, experiment_missing = _required_artifacts_present(
        artifacts,
        {"experiment_registry", "experiment_items", "experiment_queue", "experiment_program_summary"},
    )
    checks.append(
        CheckResult(
            "experiment_outputs",
            "pass" if experiment_ok else "fail",
            "experiment artifacts present" if experiment_ok else f"missing={experiment_missing}",
        )
    )

    adversarial_ok, adversarial_missing = _required_artifacts_present(
        artifacts,
        {"adversarial_critic_report", "alternate_explanations", "winner_survival_report", "adversarial_score_summary"},
    )
    checks.append(
        CheckResult(
            "adversarial_outputs",
            "pass" if adversarial_ok else "fail",
            "adversarial artifacts present" if adversarial_ok else f"missing={adversarial_missing}",
        )
    )

    operator_ok, operator_missing = _required_artifacts_present(
        artifacts,
        {"run_registry", "lifecycle_transition_log", "review_packet", "promotion_execution_report", "operator_workflow_summary"},
    )
    checks.append(
        CheckResult(
            "operator_lifecycle_inspection",
            "pass" if operator_ok else "fail",
            "operator lifecycle artifacts present" if operator_ok else f"missing={operator_missing}",
        )
    )

    hardening_ok, hardening_missing = _required_artifacts_present(
        artifacts,
        {"release_candidate_report", "canonical_field_map", "compatibility_check_report"},
    )
    replay_present = "replay_report" in artifacts
    hardening_status = "pass" if hardening_ok and replay_present else ("warn" if hardening_ok else "fail")
    details = "hardening/release artifacts present"
    if hardening_ok and not replay_present:
        details = "release artifacts present; replay_report not available (non-blocking in fallback/local smoke)"
    elif not hardening_ok:
        details = f"missing={hardening_missing}"
    checks.append(
        CheckResult(
            "replay_release_candidate_inspection",
            hardening_status,
            details,
        )
    )

    report = _build_release_polish_report(run_id=run_id, compare_run_id=compare_run_id, checks=checks)
    output_path = Path(args.output) if args.output else Path(args.artifacts_dir) / "release" / f"{run_id}-release-polish-report.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    payload = {"run_id": run_id, "report_path": str(output_path), **report["smoke_matrix_pass_fail"]}
    print(json.dumps(payload, indent=2))
    return 0 if report["smoke_matrix_pass_fail"]["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
