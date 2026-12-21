from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODE_ENV = {
    "fallback": "env/fallback.env",
    "mixed": "env/mixed.env",
    "real": "env/real.env",
}
MODE_EXPECT = {
    "fallback": "fallback",
    "mixed": "any",
    "real": "real",
}


def _run(cmd: list[str], extra_env: dict[str, str] | None = None) -> int:
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    proc = subprocess.run(cmd, cwd=ROOT, env=env)
    return proc.returncode


def _compose(mode: str, args: list[str]) -> int:
    return _run(["docker", "compose", "--profile", mode, *args])


def _mode_env(mode: str) -> dict[str, str]:
    env_file = ROOT / MODE_ENV[mode]
    loaded: dict[str, str] = {}
    with env_file.open("r", encoding="utf-8") as handle:
        for raw in handle:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            loaded[key.strip()] = value.strip()
    return loaded


def _wait_for_health(base_url: str, timeout_seconds: int = 90) -> bool:
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"{base_url.rstrip('/')}/health", timeout=5) as response:
                if response.status == 200:
                    return True
        except (urllib.error.URLError, TimeoutError):
            pass
        time.sleep(2)
    return False


def _fetch_runtime_diagnostics(base_url: str, token: str = "") -> dict:
    auth_token = token or os.getenv("ARN_API_TOKEN", "")
    headers = {"Authorization": f"Bearer {auth_token}"} if auth_token else {}
    request = urllib.request.Request(
        f"{base_url.rstrip('/')}/diagnostics/runtime",
        headers=headers,
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))


def _summarize_runtime(runtime_payload: dict) -> dict[str, list[str]]:
    planes = runtime_payload.get("runtime", {}).get("planes", {})
    real_planes: list[str] = []
    fallback_planes: list[str] = []
    misconfigured_planes: list[str] = []

    for plane_name, details in planes.items():
        mode = details.get("mode", "unknown")
        status = details.get("status", "unknown")
        blocker = details.get("blocker")
        if mode == "real" and status.startswith("ok") and not blocker:
            real_planes.append(plane_name)
        elif mode == "fallback" and status.startswith("ok") and not blocker:
            fallback_planes.append(plane_name)
        else:
            misconfigured_planes.append(plane_name)

    return {
        "real_now": sorted(real_planes),
        "fallback_now": sorted(fallback_planes),
        "misconfigured_now": sorted(misconfigured_planes),
    }


def cmd_boot(mode: str, detach: bool = True, wait_for_health: bool = True) -> int:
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

    mode_env = _mode_env(mode)
    api_url = mode_env.get("ARN_API_BASE_URL", "http://localhost:8000")
    if wait_for_health and not _wait_for_health(api_url):
        print(f"api health check timed out at {api_url}")
        return 1

    return _run(
        [sys.executable, "scripts/validate_integrations.py", "--expect", MODE_EXPECT[mode]],
        extra_env=mode_env,
    )


def cmd_smoke(mode: str) -> int:
    mode_env = _mode_env(mode)
    rc = _run([sys.executable, "scripts/validate_integrations.py", "--expect", MODE_EXPECT[mode]], extra_env=mode_env)
    if rc != 0:
        return rc
    rc = _run([sys.executable, "scripts/smoke_test.py"], extra_env=mode_env)
    if rc != 0:
        return rc
    return _run([sys.executable, "scripts/runtime_smoke.py", "--mode", mode], extra_env=mode_env)


def cmd_diagnostics(mode: str) -> int:
    return _run(
        [sys.executable, "scripts/validate_integrations.py", "--expect", MODE_EXPECT[mode]],
        extra_env=_mode_env(mode),
    )


def cmd_inspect(mode: str, json_only: bool = False) -> int:
    mode_env = _mode_env(mode)
    base_url = os.getenv("ARN_API_BASE_URL") or mode_env.get("ARN_API_BASE_URL", "http://localhost:8000")
    token = os.getenv("ARN_API_TOKEN") or mode_env.get("ARN_API_TOKEN", "")
    try:
        payload = _fetch_runtime_diagnostics(base_url, token=token)
    except Exception as exc:
        print(f"failed to fetch runtime diagnostics from {base_url}: {exc}")
        return 1

    summary = _summarize_runtime(payload)
    if json_only:
        print(json.dumps({"summary": summary, "payload": payload}, indent=2))
        return 0

    print(json.dumps(payload, indent=2))
    print("\n--- runtime summary ---")
    print(f"real right now: {', '.join(summary['real_now']) or '<none>'}")
    print(f"fallback right now: {', '.join(summary['fallback_now']) or '<none>'}")
    print(f"misconfigured right now: {', '.join(summary['misconfigured_now']) or '<none>'}")
    return 0


def cmd_down() -> int:
    return _run(["docker", "compose", "down", "-v"])


def main() -> int:
    parser = argparse.ArgumentParser(description="Runtime bootstrap/orchestration helper")
    sub = parser.add_subparsers(dest="command", required=True)

    boot = sub.add_parser("boot", help="Boot compose stack in a mode")
    boot.add_argument("--mode", choices=["fallback", "mixed", "real"], required=True)
    boot.add_argument("--no-detach", action="store_true")
    boot.add_argument("--no-wait", action="store_true")

    smoke = sub.add_parser("smoke", help="Run validation + smoke test in a mode")
    smoke.add_argument("--mode", choices=["fallback", "mixed", "real"], required=True)

    diagnostics = sub.add_parser("diagnostics", help="Show integration diagnostics for mode profile")
    diagnostics.add_argument("--mode", choices=["fallback", "mixed", "real"], default="fallback")

    inspect = sub.add_parser("inspect", help="Fetch live runtime diagnostics from running API")
    inspect.add_argument("--mode", choices=["fallback", "mixed", "real"], default="fallback")
    inspect.add_argument("--json", action="store_true")

    sub.add_parser("down", help="Stop stack and remove volumes")

    args = parser.parse_args()

    if args.command == "boot":
        return cmd_boot(args.mode, detach=not args.no_detach, wait_for_health=not args.no_wait)
    if args.command == "smoke":
        return cmd_smoke(args.mode)
    if args.command == "diagnostics":
        return cmd_diagnostics(args.mode)
    if args.command == "inspect":
        return cmd_inspect(args.mode, json_only=args.json)
    if args.command == "down":
        return cmd_down()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
