from __future__ import annotations

import os
from typing import Any


class LangfuseClient:
    def __init__(self):
        self.enabled = os.getenv("ARN_LANGFUSE_ENABLED", "false").lower() == "true"
        self._client = None
        if self.enabled:
            try:
                from langfuse import Langfuse

                self._client = Langfuse(
                    public_key=os.getenv("LANGFUSE_PUBLIC_KEY"),
                    secret_key=os.getenv("LANGFUSE_SECRET_KEY"),
                    host=os.getenv("LANGFUSE_HOST"),
                )
            except Exception:
                self.enabled = False

    def trace(self, name: str, payload: dict[str, Any]) -> None:
        if not self.enabled or self._client is None:
            return
        trace = self._client.trace(name=name, input=payload)
        trace.event(name=f"{name}:event", input=payload)
        self._client.flush()
