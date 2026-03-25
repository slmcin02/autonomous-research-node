from __future__ import annotations

import os
from typing import Any

from services.config import get_settings


class LangfuseClient:
    def __init__(self):
        cfg = get_settings()
        self.enabled = cfg.langfuse_enabled
        self.mode = "real" if cfg.langfuse_enabled else "fallback"
        self.backend = "langfuse" if cfg.langfuse_enabled else "noop"
        self.status = "disabled"
        self.last_error: str | None = None
        self._client = None
        self._root_trace = None
        if self.enabled:
            missing = [name for name in ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY", "LANGFUSE_HOST") if not os.getenv(name)]
            if missing:
                self.last_error = f"missing credentials: {', '.join(missing)}"
                self.enabled = False
                self.mode = "fallback"
                self.backend = "noop"
                self.status = "disabled_missing_credentials"
                return
            try:
                from langfuse import Langfuse

                self._client = Langfuse(
                    public_key=os.getenv("LANGFUSE_PUBLIC_KEY"),
                    secret_key=os.getenv("LANGFUSE_SECRET_KEY"),
                    host=os.getenv("LANGFUSE_HOST"),
                )
                self.mode = "real"
                self.backend = "langfuse"
                self.status = "real_langfuse"
            except Exception as exc:
                self.enabled = False
                self.mode = "fallback"
                self.backend = "noop"
                self.last_error = str(exc)
                self.status = "fallback_noop"

    def start_run(self, run_id: str, payload: dict[str, Any]) -> None:
        if not self.enabled or self._client is None:
            return
        self._root_trace = self._client.trace(name="orchestrator.run", id=run_id, input=payload)

    def end_run(self, payload: dict[str, Any]) -> None:
        if not self.enabled or self._client is None or self._root_trace is None:
            return
        self._root_trace.event(name="orchestrator.run.completed", output=payload)
        self._client.flush()

    def trace(self, name: str, payload: dict[str, Any]) -> None:
        if not self.enabled or self._client is None:
            return
        if self._root_trace is not None:
            self._root_trace.event(name=name, input=payload)
            return
        trace = self._client.trace(name=name, input=payload)
        trace.event(name=f"{name}:event", input=payload)
        self._client.flush()

    def trace_node_start(self, run_id: str, node_name: str, payload: dict[str, Any]) -> None:
        self.trace(f"node:{node_name}:start", {"run_id": run_id, **payload})

    def trace_node_end(self, run_id: str, node_name: str, payload: dict[str, Any]) -> None:
        self.trace(f"node:{node_name}:end", {"run_id": run_id, **payload})
