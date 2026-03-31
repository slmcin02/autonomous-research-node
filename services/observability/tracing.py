from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


def trace_event(name: str, payload: dict) -> dict:
    return {"event": name, "payload": payload, "timestamp": datetime.now(timezone.utc).isoformat()}


class FallbackTracer:
    """Local no-op tracer used when Langfuse is disabled or unavailable."""

    def __init__(self) -> None:
        self.enabled = False
        self.mode = "fallback"
        self.backend = "fallback_tracer"
        self.status = "fallback_noop"
        self.events: list[dict[str, Any]] = []

    def start_run(self, run_id: str, payload: dict[str, Any]) -> None:
        self.events.append(trace_event("run:start", {"run_id": run_id, **payload}))

    def end_run(self, payload: dict[str, Any]) -> None:
        self.events.append(trace_event("run:end", payload))

    def trace(self, name: str, payload: dict[str, Any]) -> None:
        self.events.append(trace_event(name, payload))

    def trace_node_start(self, run_id: str, node_name: str, payload: dict[str, Any]) -> None:
        self.trace(f"node:{node_name}:start", {"run_id": run_id, **payload})

    def trace_node_end(self, run_id: str, node_name: str, payload: dict[str, Any]) -> None:
        self.trace(f"node:{node_name}:end", {"run_id": run_id, **payload})
