from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from services.stack_contract import _probe_bounded_execution


def _classify(details: dict[str, object], verified: bool) -> str:
    if verified:
        return "verified"
    if not bool(details.get("docker_binary_present", False)):
        return "missing"
    if not bool(details.get("docker_daemon_reachable", False)):
        return "installed_but_unreachable"
    return "installed_but_unverified"


def main() -> int:
    parser = argparse.ArgumentParser(description="Bootstrap Docker bounded runtime lane (safe dry-run by default).")
    parser.add_argument("--yes", action="store_true", help="Execute install/bootstrap commands.")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON payload.")
    args = parser.parse_args()

    probe = _probe_bounded_execution()
    details = probe.get("probe_details", {})
    status = _classify(details, bool(probe.get("validation_pass")))

    commands = [
        "curl -fsSL https://get.docker.com | sh",
        "docker info",
        'docker run --rm --network none alpine:3.20 sh -c "echo bounded_runtime_ok"',
    ]
    executed: list[dict[str, object]] = []
    if args.yes and status != "verified":
        for command in commands:
            completed = subprocess.run(["bash", "-lc", command], capture_output=True, text=True, check=False)
            executed.append(
                {
                    "command": command,
                    "returncode": completed.returncode,
                    "stdout_excerpt": completed.stdout.strip()[:240],
                    "stderr_excerpt": completed.stderr.strip()[:240],
                }
            )

    refreshed = _probe_bounded_execution()
    refreshed_details = refreshed.get("probe_details", {})
    refreshed_status = _classify(refreshed_details, bool(refreshed.get("validation_pass")))

    payload = {
        "lane": "docker_open_interpreter",
        "bootstrap_mode": "execute" if args.yes else "dry_run",
        "status": refreshed_status,
        "missing_vs_installed": {
            "docker_binary_present": bool(refreshed_details.get("docker_binary_present", False)),
            "docker_daemon_reachable": bool(refreshed_details.get("docker_daemon_reachable", False)),
            "bounded_runtime_verified": bool(refreshed_details.get("bounded_runtime_verified", False)),
            "open_interpreter_policy_verified": bool(refreshed_details.get("open_interpreter_policy_verified", False)),
        },
        "commands": commands,
        "executed_commands": executed,
        "verify_command": "python scripts/verify_docker_runtime.py",
        "next_action": refreshed_details.get("next_action", "Run docker bounded execution check"),
    }

    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"[docker_open_interpreter] mode={payload['bootstrap_mode']} status={payload['status']}")
        for command in commands:
            print(f"$ {command}")
        if args.yes:
            for row in executed:
                print(f"executed rc={row['returncode']} :: {row['command']}")
        print(f"verify: {payload['verify_command']}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
