from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
from uuid import uuid4


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def stable_id(prefix: str, text: str) -> str:
    return f"{prefix}_{sha256(text.encode()).hexdigest()[:12]}"

def new_run_id() -> str:
    """Unique invocation ID; unlike content IDs it must never overwrite history."""
    return "run_" + uuid4().hex
