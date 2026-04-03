from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from services.config import get_settings
from services.stack_contract import _probe_lean_runtime


def _classify(details: dict[str, object], verified: bool) -> str:
    if verified:
        return "verified"
    if not bool(details.get("binary_present", False)):
        return "missing"
    if not bool(details.get("toolchain_present", False)):
        return "installed_but_unreachable"
    return "installed_but_unverified"


def main() -> int:
    parser = argparse.ArgumentParser(description="Bootstrap Lean 4 runtime lane (safe dry-run by default).")
    parser.add_argument("--yes", action="store_true", help="Execute install/bootstrap commands.")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON payload.")
    args = parser.parse_args()

    probe = _probe_lean_runtime(get_settings())
    details = probe.get("probe_details", {})
    status = _classify(details, bool(probe.get("validation_pass")))

    commands = [
        "curl https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh -sSf | sh -s -- -y",
        'bash -lc "source \"$HOME/.elan/env\" && lean --version"',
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

    refreshed = _probe_lean_runtime(get_settings())
    refreshed_details = refreshed.get("probe_details", {})
    refreshed_status = _classify(refreshed_details, bool(refreshed.get("validation_pass")))

    payload = {
        "lane": "lean4",
        "bootstrap_mode": "execute" if args.yes else "dry_run",
        "status": refreshed_status,
        "missing_vs_installed": {
            "binary_present": bool(refreshed_details.get("binary_present", False)),
            "toolchain_present": bool(refreshed_details.get("toolchain_present", False)),
            "verification_attempted": bool(refreshed_details.get("verification_attempted", False)),
            "verified": bool(refreshed.get("validation_pass", False)),
        },
        "commands": commands,
        "executed_commands": executed,
        "verify_command": "python scripts/verify_lean_runtime.py",
        "next_action": refreshed_details.get("next_action", "Run Lean verification"),
    }

    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"[lean4] mode={payload['bootstrap_mode']} status={payload['status']}")
        for command in commands:
            print(f"$ {command}")
        if args.yes:
            for row in executed:
                print(f"executed rc={row['returncode']} :: {row['command']}")
        print(f"verify: {payload['verify_command']}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
