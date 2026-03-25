from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODE_ENV = {
    "fallback": "env/fallback.env",
    "mixed": "env/mixed.env",
    "real": "env/real.env",
}


def _run(cmd: list[str], extra_env: dict[str, str] | None = None) -> int:
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    proc = subprocess.run(cmd, cwd=ROOT, env=env)
    return proc.returncode


def _compose(mode: str, args: list[str]) -> int:
    return _run(["docker", "compose", "--profile", mode, *args])


def cmd_boot(mode: str, detach: bool = True) -> int:
    env_file = MODE_ENV[mode]
    if not (ROOT / env_file).exists():
        print(f"missing env profile: {env_file}")
        return 2
    up_args = ["up", "--build"]
    if detach:
        up_args.append("-d")
    rc = _compose(mode, up_args)
    if rc != 0:
        return rc
    return _run([sys.executable, "scripts/validate_integrations.py", "--expect", "any"])


def cmd_smoke(mode: str) -> int:
    expectations = {
        "fallback": "fallback",
        "mixed": "any",
        "real": "real",
    }
    rc = _run([sys.executable, "scripts/validate_integrations.py", "--expect", expectations[mode]])
    if rc != 0:
        return rc
    return _run([sys.executable, "scripts/smoke_test.py"])


def cmd_diagnostics() -> int:
    return _run([sys.executable, "scripts/validate_integrations.py", "--expect", "any"])


def cmd_down() -> int:
    return _run(["docker", "compose", "down", "-v"])


def main() -> int:
    parser = argparse.ArgumentParser(description="Runtime bootstrap/orchestration helper")
    sub = parser.add_subparsers(dest="command", required=True)

    boot = sub.add_parser("boot", help="Boot compose stack in a mode")
    boot.add_argument("--mode", choices=["fallback", "mixed", "real"], required=True)
    boot.add_argument("--no-detach", action="store_true")

    smoke = sub.add_parser("smoke", help="Run validation + smoke test in a mode")
    smoke.add_argument("--mode", choices=["fallback", "mixed", "real"], required=True)

    sub.add_parser("diagnostics", help="Show integration diagnostics")
    sub.add_parser("down", help="Stop stack and remove volumes")

    args = parser.parse_args()

    if args.command == "boot":
        return cmd_boot(args.mode, detach=not args.no_detach)
    if args.command == "smoke":
        return cmd_smoke(args.mode)
    if args.command == "diagnostics":
        return cmd_diagnostics()
    if args.command == "down":
        return cmd_down()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
