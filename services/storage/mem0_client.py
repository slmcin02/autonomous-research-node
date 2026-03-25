from __future__ import annotations

import os


class MemoryAdapter:
    mode: str = "unknown"

    def recall(self, scope: str) -> dict:
        raise NotImplementedError

    def remember(self, scope: str, note: str, project: str) -> None:
        raise NotImplementedError


class Mem0Adapter(MemoryAdapter):
    mode = "real"

    def __init__(self, config_path: str):
        from mem0 import Memory

        self._memory = Memory.from_config_path(config_path) if config_path.endswith(".json") else Memory()

    def recall(self, scope: str) -> dict:
        response = self._memory.search(query="project context", user_id=scope, limit=20)
        memories = [item.get("memory", "") for item in response.get("results", [])]
        return {"notes": [m for m in memories if m]}

    def remember(self, scope: str, note: str, project: str) -> None:
        self._memory.add(note, user_id=scope, metadata={"project": project, "scope": scope})


class FallbackMemoryAdapter(MemoryAdapter):
    mode = "fallback"

    def __init__(self):
        self._notes: dict[str, list[str]] = {}

    def recall(self, scope: str) -> dict:
        return {"notes": self._notes.get(scope, [])}

    def remember(self, scope: str, note: str, project: str) -> None:
        _ = project
        self._notes.setdefault(scope, []).append(note)


class Mem0Client:
    """Mem0 facade with explicit real/fallback adapter modes."""

    def __init__(self, path: str):
        self.project = os.getenv("ARN_MEM0_PROJECT", "autonomous-research-node")
        self.mode = "fallback"
        enable_real = os.getenv("ARN_MEM0_ENABLED", "false").lower() == "true"

        if enable_real:
            try:
                self.adapter: MemoryAdapter = Mem0Adapter(path)
                self.mode = self.adapter.mode
                return
            except Exception:
                pass

        self.adapter = FallbackMemoryAdapter()
        self.mode = self.adapter.mode

    def recall(self, project_id: str | None) -> dict:
        return self.adapter.recall(project_id or "default")

    def remember(self, project_id: str | None, note: str) -> None:
        self.adapter.remember(project_id or "default", note, self.project)
