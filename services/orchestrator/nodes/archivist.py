import json
from pathlib import Path

from services.orchestrator.artifacts import write_run_artifact
from services.orchestrator.research_artifacts import artifact_versions, validate_or_raise
from services.orchestrator.state import ClaimRecord, RunState
from services.storage.provenance import now_iso, stable_id


def run(state: RunState, artifacts_dir: str, tracer=None) -> RunState:
    archive_id = stable_id("arc", state.run_id + now_iso())
    out_dir = Path(artifacts_dir) / "claims"
    out_dir.mkdir(parents=True, exist_ok=True)
    claims = [
        ClaimRecord(
            claim_id=c.claim_id,
            statement=c.text,
            status=c.status,
            confidence=c.confidence,
            uncertainty_notes=c.uncertainty_notes,
            formalizable=c.formalizable,
            causal_status=c.causal_status,
            evidence_for=c.evidence_ids,
            evidence_against=c.opposing_evidence_ids,
        ).model_dump()
        for c in state.candidate_claims
    ]

    state.archive_id = archive_id
    expected_artifact_paths = {
        "evidence_package": f"{artifacts_dir}/runs/{state.run_id}/evidence_package.json",
        "synthesis": f"{artifacts_dir}/runs/{state.run_id}/synthesis.json",
        "critique": f"{artifacts_dir}/runs/{state.run_id}/critique.json",
        "final_result": f"{artifacts_dir}/runs/{state.run_id}/final_result.json",
        "run_summary": f"{artifacts_dir}/runs/{state.run_id}/run_summary.json",
    }
    final_result = {
        "run_id": state.run_id,
        "archive_id": archive_id,
        "query": state.user_query,
        "generated_at_utc": now_iso(),
        "artifact_schema_versions": artifact_versions(),
        "run_metadata": state.run_metadata,
        "claims": claims,
        "causal_notes": state.causal_notes,
        "formal_notes": state.formal_notes,
        "execution_notes": state.execution_notes,
        "node_progress": [*state.node_progress, "archivist"],
    }

    summary = {
        "run_id": state.run_id,
        "archive_id": archive_id,
        "generated_at_utc": now_iso(),
        "artifact_schema_versions": artifact_versions(),
        "run_metadata": state.run_metadata,
        "artifact_paths": expected_artifact_paths,
        "node_progress": [*state.node_progress, "archivist"],
        "claim_count": len(claims),
        "evidence_count": len(state.evidence_package.get("evidence", [])),
    }
    validate_or_raise(
        {
            "evidence_package": state.evidence_package,
            "synthesis": state.synthesis_output,
            "critique": state.critique_output,
            "final_result": final_result,
            "run_summary": summary,
        }
    )

    state.artifact_paths["evidence_package"] = write_run_artifact(artifacts_dir, state.run_id, "evidence_package", state.evidence_package)
    state.artifact_paths["synthesis"] = write_run_artifact(artifacts_dir, state.run_id, "synthesis", state.synthesis_output)
    state.artifact_paths["critique"] = write_run_artifact(artifacts_dir, state.run_id, "critique", state.critique_output)
    state.artifact_paths["final_result"] = write_run_artifact(artifacts_dir, state.run_id, "final_result", final_result)
    summary["artifact_paths"] = {**state.artifact_paths, "run_summary": expected_artifact_paths["run_summary"]}
    state.artifact_paths["run_summary"] = write_run_artifact(artifacts_dir, state.run_id, "run_summary", summary)
    state.node_progress.append("archivist")

    file = out_dir / f"{archive_id}.json"
    payload = {"run_id": state.run_id, "claims": claims, "node_progress": state.node_progress, "artifacts": state.artifact_paths}
    file.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    if tracer is not None:
        tracer.trace(
            "storage:archive_write",
            {"run_id": state.run_id, "archive_id": archive_id, "path": str(file), "artifact_paths": state.artifact_paths},
        )

    return state
