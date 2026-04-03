from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from services.stack_contract import _probe_bounded_execution


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify Docker bounded execution + daemon reachability.")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON payload.")
    args = parser.parse_args()

    probe = _probe_bounded_execution()
    details = probe.get("probe_details", {})
    ok = bool(probe.get("validation_pass", False))
    if ok:
        readiness = "verified"
    elif not details.get("docker_binary_present"):
        readiness = "missing"
    elif not details.get("docker_daemon_reachable"):
        readiness = "installed_but_unreachable"
    else:
        readiness = "installed_but_unverified"

    payload = {
        "lane": "docker_open_interpreter",
        "ok": ok,
        "status": "verified" if ok else "failed",
        "readiness_level": readiness,
        "bounded_runtime_exit_code": details.get("bounded_runtime_exit_code"),
        "open_interpreter_policy_verified": details.get("open_interpreter_policy_verified"),
        "summary": details.get("next_action", "Docker runtime verification complete."),
        "remediation_command": details.get("remediation_command", "python scripts/bootstrap_docker_runtime.py --yes"),
    }
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"[docker_open_interpreter] status={payload['status']} readiness={payload['readiness_level']}")
        print(f"summary: {payload['summary']}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
