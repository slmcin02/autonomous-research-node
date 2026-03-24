from __future__ import annotations

import json
from pathlib import Path


class GraphitiClient:
    def __init__(self, path: str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.write_text(json.dumps({"entities": [], "edges": []}), encoding="utf-8")

    def add_edge(self, src: str, rel: str, dst: str, provenance: str) -> None:
        data = json.loads(self.path.read_text(encoding="utf-8"))
        data["edges"].append({"src": src, "rel": rel, "dst": dst, "provenance": provenance})
        self.path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def search_related(self, entity: str) -> list[dict]:
        data = json.loads(self.path.read_text(encoding="utf-8"))
        return [e for e in data["edges"] if e["src"] == entity or e["dst"] == entity]
