from __future__ import annotations

from datetime import datetime, timezone


def trace_event(name: str, payload: dict) -> dict:
    return {"event": name, "payload": payload, "timestamp": datetime.now(timezone.utc).isoformat()}
