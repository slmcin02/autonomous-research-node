from __future__ import annotations

import os


class Mem0Client:
    def __init__(self, path: str):
        self.project = os.getenv("ARN_MEM0_PROJECT", "autonomous-research-node")
        self.enabled = os.getenv("ARN_MEM0_ENABLED", "false").lower() == "true"
        self._memory = None
        self._local_notes: dict[str, list[str]] = {}

        if self.enabled:
            try:
                from mem0 import Memory

                # path can be a JSON config file for OSS Mem0 setup.
                self._memory = Memory.from_config_path(path) if path.endswith(".json") else Memory()
            except Exception:
                self.enabled = False

    def recall(self, project_id: str | None) -> dict:
        scope = project_id or "default"
        if self.enabled and self._memory is not None:
            response = self._memory.search(query="project context", user_id=scope, limit=20)
            memories = [item.get("memory", "") for item in response.get("results", [])]
            return {"notes": [m for m in memories if m]}
        return {"notes": self._local_notes.get(scope, [])}

    def remember(self, project_id: str | None, note: str) -> None:
        scope = project_id or "default"
        if self.enabled and self._memory is not None:
            self._memory.add(note, user_id=scope, metadata={"project": self.project, "scope": scope})
            return
        self._local_notes.setdefault(scope, []).append(note)
