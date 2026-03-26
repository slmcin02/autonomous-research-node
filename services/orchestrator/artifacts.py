from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def run_dir(artifacts_dir: str, run_id: str) -> Path:
    path = Path(artifacts_dir) / "runs" / run_id
    path.mkdir(parents=True, exist_ok=True)
    return path


def write_run_artifact(artifacts_dir: str, run_id: str, name: str, payload: dict[str, Any]) -> str:
    out = run_dir(artifacts_dir, run_id) / f"{name}.json"
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return str(out)
