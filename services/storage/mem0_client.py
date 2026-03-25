from __future__ import annotations

import json
import os
from pathlib import Path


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

        cfg = _load_mem0_config(config_path)
        if cfg:
            self._memory = Memory.from_config(cfg)
        elif config_path.endswith(".json") and Path(config_path).exists():
            self._memory = Memory.from_config_path(config_path)
        else:
            self._memory = Memory()

    def recall(self, scope: str) -> dict:
        response = self._memory.search(query="project context", user_id=scope, limit=20)
        memories = [item.get("memory", "") for item in response.get("results", [])]
        return {"notes": [m for m in memories if m], "memory_mode": self.mode}

    def remember(self, scope: str, note: str, project: str) -> None:
        self._memory.add(note, user_id=scope, metadata={"project": project, "scope": scope})


class FallbackMemoryAdapter(MemoryAdapter):
    mode = "fallback"

    def __init__(self):
        self._notes: dict[str, list[str]] = {}

    def recall(self, scope: str) -> dict:
        return {"notes": self._notes.get(scope, []), "memory_mode": self.mode}

    def remember(self, scope: str, note: str, project: str) -> None:
        _ = project
        self._notes.setdefault(scope, []).append(note)


def _load_mem0_config(config_path: str) -> dict | None:
    raw_json = os.getenv("ARN_MEM0_CONFIG_JSON", "").strip()
    if raw_json:
        try:
            return json.loads(raw_json)
        except Exception:
            return None

    if not config_path:
        return None

    path = Path(config_path)
    if not path.exists() or not config_path.endswith(".json"):
        return None

    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


class Mem0Client:
    """Mem0 facade with explicit real/fallback adapter modes."""

    def __init__(self, path: str):
        self.project = os.getenv("ARN_MEM0_PROJECT", "autonomous-research-node")
        self.default_scope = os.getenv("ARN_MEM0_USER_ID", "default")
        self.mode = "fallback"
        self.status = "fallback_in_memory"
        self.last_error: str | None = None
        enable_real = os.getenv("ARN_MEM0_ENABLED", "false").lower() == "true"
        strict_startup = os.getenv("ARN_MEM0_STRICT_STARTUP", "false").lower() == "true"

        if enable_real:
            try:
                if strict_startup and not (_load_mem0_config(path) or (path.endswith(".json") and Path(path).exists())):
                    raise ValueError("ARN_MEM0_STRICT_STARTUP=true but no valid Mem0 config is available")
                self.adapter: MemoryAdapter = Mem0Adapter(path)
                self.mode = self.adapter.mode
                self.status = "real_mem0"
                return
            except Exception as exc:
                self.last_error = str(exc)
                if strict_startup:
                    raise

        self.adapter = FallbackMemoryAdapter()
        self.mode = self.adapter.mode
        self.status = "fallback_in_memory"

    def recall(self, project_id: str | None) -> dict:
        return self.adapter.recall(project_id or self.default_scope)

    def remember(self, project_id: str | None, note: str) -> None:
        self.adapter.remember(project_id or self.default_scope, note, self.project)
