from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from services.config import settings
from services.storage.graphiti_client import GraphitiClient
from services.storage.lancedb_store import LanceDBStore
from services.storage.mem0_client import Mem0Client


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate integration mode wiring.")
    parser.add_argument("--expect", choices=["real", "fallback", "any"], default="any")
    args = parser.parse_args()

    retrieval = LanceDBStore(settings.lance_path)
    graph = GraphitiClient(settings.graph_path)
    mem0 = Mem0Client(settings.mem0_path)
    modes = {"retrieval": retrieval.mode, "graph": graph.mode, "memory": mem0.mode}
    print(json.dumps({"modes": modes, "graph_status": graph.status, "mem0_status": mem0.status}, indent=2))

    if args.expect == "any":
        return 0
    if args.expect == "real" and all(mode == "real" for mode in modes.values()):
        return 0
    if args.expect == "fallback" and all(mode == "fallback" for mode in modes.values()):
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
