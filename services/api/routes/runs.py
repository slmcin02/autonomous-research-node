import json
import os
import re
import tempfile
from pathlib import Path
from uuid import uuid4

from services.api.deps import orchestrator, run_store
from services.config import get_settings
from services.orchestrator.state import RunRequest, RunState
from services.storage.provenance import stable_id


def _run_directory(run_id: str) -> Path | None:
    if not re.fullmatch(r"run_[0-9a-f]{12}", run_id):
        return None
    base = (Path(get_settings().artifacts_dir) / "runs").resolve()
    path = base / run_id
    if path.resolve() != path:
        return None
    return path


def _persist_completed_run(state: dict) -> None:
    """Save the API response inside the existing validated run archive."""
    directory = _run_directory(state["run_id"])
    if directory is None:
        raise ValueError("invalid_run_identity")
    summary_path = directory / "run_summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    if summary.get("run_id") != state["run_id"] or summary.get("archive_id") != state["archive_id"]:
        raise ValueError("run_archive_identity_mismatch")
    target = directory / "run_state.json"
    if target.exists():
        raise FileExistsError("run_state_already_exists")
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=directory, prefix=".run_state_", suffix=".tmp", delete=False,
        ) as handle:
            temporary = Path(handle.name)
            json.dump(state, handle, allow_nan=False)
            handle.flush()
            os.fsync(handle.fileno())
        # One writer owns a newly generated run ID. Do not expose partial JSON.
        os.replace(temporary, target)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def create_run(req: RunRequest) -> dict:
    # A query is not an execution identity. Reusing a deterministic ID
    # overwrites previous artifacts and can create self-parenting lineage.
    run_id = stable_id("run", f"{req.query}:{req.project_id or ''}:{uuid4().hex}")
    continuation_source_run_id = req.continue_from_run_id or (req.prior_run_ids[0] if req.prior_run_ids else None)
    bootstrap_ids = list(dict.fromkeys(
        ([continuation_source_run_id] if continuation_source_run_id else []) + list(req.prior_run_ids)
    ))
    state = RunState(
        run_id=run_id,
        user_query=req.query,
        project_id=req.project_id,
        bootstrap_prior_run_ids=bootstrap_ids,
        bootstrap_limit=max(1, int(req.bootstrap_limit or 3)),
        continuation_source_run_id=continuation_source_run_id,
        continuation_rationale=req.continuation_rationale,
        resumed_stages=list(req.resume_stages),
        review_outcome=req.review_outcome,
    )
    final = orchestrator.run(state)
    payload = final.model_dump()
    if final.archive_id and "archivist" in final.node_progress:
        _persist_completed_run(payload)
    run_store[run_id] = payload
    return {"run_id": run_id, "status": "completed"}


def get_run(run_id: str) -> dict:
    if run_id in run_store:
        return run_store[run_id]
    directory = _run_directory(run_id)
    if directory is None:
        return {"error": "run not found"}
    summary_path = directory / "run_summary.json"
    state_path = directory / "run_state.json"
    if not summary_path.is_file():
        return {"error": "run not found"}
    if any(p.resolve() != p for p in (summary_path, state_path)):
        return {"error": "run archive identity mismatch"}
    try:
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        if (
            not isinstance(summary, dict)
            or summary.get("run_id") != run_id
            or not summary.get("archive_id")
        ):
            return {"error": "run archive identity mismatch"}
        if not state_path.is_file():
            return {"error": "full run state not persisted", "archived_summary_available": True}
        payload = json.loads(state_path.read_text(encoding="utf-8"))
        if (
            not isinstance(payload, dict)
            or payload.get("run_id") != run_id
            or payload.get("archive_id") != summary["archive_id"]
        ):
            return {"error": "run archive identity mismatch"}
    except (OSError, ValueError, UnicodeError):
        return {"error": "run archive unreadable"}
    return payload
