from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from services.config import get_settings
from services.storage.graphiti_client import GraphitiClient
from services.storage.lancedb_store import LanceDBStore
from services.storage.mem0_client import Mem0Client


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate integration mode wiring.")
    parser.add_argument("--expect", choices=["real", "fallback", "any"], default="any")
    args = parser.parse_args()

    cfg = get_settings()
    checks = {
        "graph_backend_selection": cfg.validate_graph_backend_selection(),
        "graphiti_contract": cfg.validate_graphiti_runtime_contract(),
        "mem0_strict_startup": cfg.validate_mem0_strict_startup(),
        "embedding_provider": cfg.validate_embedding_provider_selection(),
        "rerank_settings": cfg.validate_rerank_settings(),
        "langfuse_enablement": cfg.validate_langfuse_enablement(),
    }

    errors: list[str] = []
    modes: dict[str, str] = {}
    statuses: dict[str, str] = {}

    retrieval = LanceDBStore(cfg.lance_path)
    modes["retrieval"] = retrieval.mode
    statuses["retrieval"] = retrieval.mode

    try:
        graph = GraphitiClient(cfg.graph_path)
        modes["graph"] = graph.mode
        statuses["graph"] = graph.status
    except Exception as exc:
        errors.append(f"graph startup failed: {exc}")
        modes["graph"] = "error"
        statuses["graph"] = "startup_error"

    try:
        mem0 = Mem0Client(cfg.mem0_path)
        modes["memory"] = mem0.mode
        statuses["memory"] = mem0.status
    except Exception as exc:
        errors.append(f"memory startup failed: {exc}")
        modes["memory"] = "error"
        statuses["memory"] = "startup_error"

    invalid_checks = {name: msg for name, (ok, msg) in checks.items() if not ok}
    errors.extend([f"config:{name}:{msg}" for name, msg in invalid_checks.items()])

    payload = {
        "modes": modes,
        "statuses": statuses,
        "checks": {name: {"ok": ok, "message": message} for name, (ok, message) in checks.items()},
        "errors": errors,
    }
    print(json.dumps(payload, indent=2))

    if errors:
        return 1
    if args.expect == "any":
        return 0
    if args.expect == "real" and all(mode == "real" for mode in modes.values()):
        return 0
    if args.expect == "fallback" and all(mode == "fallback" for mode in modes.values()):
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
