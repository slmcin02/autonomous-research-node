from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SYSTEMD_DIR = REPO_ROOT / "ops" / "systemd"

UNITS = [
    "arn-ollama-ensure.service",
    "arn-docker-ensure.service",
    "arn-runtime-health.service",
    "arn-runtime-health.timer",
]


def _commands(dest: str) -> list[str]:
    install_lines = [f"sudo install -m 0644 {SYSTEMD_DIR / unit} {dest}/{unit}" for unit in UNITS]
    return install_lines + [
        "sudo systemctl daemon-reload",
        "sudo systemctl enable --now arn-ollama-ensure.service",
        "sudo systemctl enable --now arn-docker-ensure.service",
        "sudo systemctl enable --now arn-runtime-health.timer",
        "sudo systemctl status arn-runtime-health.timer --no-pager",
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description="Optional systemd helper installer for persistent Linux deployments.")
    parser.add_argument("--yes", action="store_true", help="Execute helper installation commands.")
    parser.add_argument("--dest", default="/etc/systemd/system", help="systemd unit destination directory.")
    args = parser.parse_args()

    commands = _commands(args.dest)
    payload: dict[str, object] = {
        "ok": True,
        "command": "install-systemd-helpers",
        "mode": "execute" if args.yes else "dry_run",
        "optional": True,
        "recommended_for": "persistent machine deployments",
        "source_dir": str(SYSTEMD_DIR),
        "destination_dir": args.dest,
        "units": UNITS,
        "commands": commands,
        "notes": [
            "This helper is optional and does not change core fallback behavior.",
            "No commands run unless --yes is supplied.",
            "Commands are printed exactly before execution.",
        ],
    }

    if args.yes:
        executed: list[dict[str, object]] = []
        for command in commands:
            print(f"$ {command}")
            completed = subprocess.run(["bash", "-lc", command], capture_output=True, text=True, check=False)
            executed.append(
                {
                    "command": command,
                    "returncode": completed.returncode,
                    "stdout_excerpt": completed.stdout.strip()[:240],
                    "stderr_excerpt": completed.stderr.strip()[:240],
                }
            )
        payload["executed_commands"] = executed
        payload["ok"] = all(row["returncode"] == 0 for row in executed)

    print(json.dumps(payload, indent=2))
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
