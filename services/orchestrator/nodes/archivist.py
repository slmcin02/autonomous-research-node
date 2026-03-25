import json
from pathlib import Path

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
    file = out_dir / f"{archive_id}.json"
    payload = {"run_id": state.run_id, "claims": claims, "node_progress": state.node_progress}
    file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    if tracer is not None:
        tracer.trace("storage:archive_write", {"run_id": state.run_id, "archive_id": archive_id, "path": str(file)})
    state.archive_id = archive_id
    state.node_progress.append("archivist")
    return state
