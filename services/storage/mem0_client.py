from __future__ import annotations

import json
from pathlib import Path


class Mem0Client:
    def __init__(self, path: str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.write_text("{}", encoding="utf-8")

    def recall(self, project_id: str | None) -> dict:
        data = json.loads(self.path.read_text(encoding="utf-8"))
        return data.get(project_id or "default", {})

    def remember(self, project_id: str | None, note: str) -> None:
        data = json.loads(self.path.read_text(encoding="utf-8"))
        key = project_id or "default"
        data.setdefault(key, {"notes": []})
        data[key]["notes"].append(note)
        self.path.write_text(json.dumps(data, indent=2), encoding="utf-8")
