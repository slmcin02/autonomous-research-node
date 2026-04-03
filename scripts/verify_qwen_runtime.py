from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from services.stack_contract import _probe_qwen_runtime


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify Ollama + qwen3:8b runtime with bounded inference.")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON payload.")
    args = parser.parse_args()

    probe = _probe_qwen_runtime()
    details = probe.get("probe_details", {})
    ok = bool(probe.get("validation_pass", False))
    if ok:
        readiness = "verified"
    elif not details.get("runtime_binary_present"):
        readiness = "missing"
    elif not details.get("runtime_service_reachable"):
        readiness = "installed_but_unreachable"
    else:
        readiness = "installed_but_unverified"

    payload = {
        "lane": "qwen3_8b",
        "ok": ok,
        "status": "verified" if ok else "failed",
        "readiness_level": readiness,
        "runtime_reason": details.get("runtime_reason"),
        "selected_model_name": details.get("selected_model_name", ""),
        "inference_exit_code": details.get("inference_exit_code"),
        "summary": details.get("next_action", "Qwen runtime verification complete."),
        "remediation_command": details.get("remediation_command", "python scripts/bootstrap_qwen_ollama.py --yes"),
    }
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"[qwen3_8b] status={payload['status']} readiness={payload['readiness_level']}")
        print(f"summary: {payload['summary']}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
