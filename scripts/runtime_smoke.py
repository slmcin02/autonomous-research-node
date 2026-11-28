from __future__ import annotations

import argparse
import json
import os
import urllib.request

EXPECTED_MODES = {
    "fallback": {"retrieval": "fallback", "graph": "fallback", "memory": "fallback", "observability": "fallback"},
    "mixed": {"retrieval": "real"},
    "real": {"retrieval": "real", "graph": "real", "memory": "real", "observability": "real"},
}


def _fetch_json(url: str) -> dict:
    token = os.getenv("ARN_API_TOKEN", "")
    headers = {"Authorization": f"Bearer {token}"} if token and not url.endswith("/health") else {}
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=15) as response:
        return json.loads(response.read().decode("utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Runtime HTTP smoke checks")
    parser.add_argument("--mode", choices=["fallback", "mixed", "real"], required=True)
    parser.add_argument("--base-url", default=os.getenv("ARN_API_BASE_URL", "http://localhost:8000"))
    args = parser.parse_args()

    base = args.base_url.rstrip("/")
    health = _fetch_json(f"{base}/health")
    runtime = _fetch_json(f"{base}/diagnostics/runtime")

    if health.get("status") != "ok" or runtime.get("status") != "ok":
        print(json.dumps({"health": health, "runtime": runtime}, indent=2))
        return 1

    planes = runtime.get("runtime", {}).get("planes", {})
    failures: list[str] = []
    for plane, expected_mode in EXPECTED_MODES[args.mode].items():
        actual_mode = planes.get(plane, {}).get("mode")
        if actual_mode != expected_mode:
            failures.append(f"plane {plane} expected mode={expected_mode}, got {actual_mode}")

    if failures:
        print(json.dumps({"mode": args.mode, "failures": failures, "planes": planes}, indent=2))
        return 1

    print(
        json.dumps(
            {
                "mode": args.mode,
                "status": "ok",
                "checked_planes": EXPECTED_MODES[args.mode],
                "planes": planes,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
