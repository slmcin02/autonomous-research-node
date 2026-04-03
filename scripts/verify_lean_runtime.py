from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from services.config import get_settings
from services.stack_contract import _probe_lean_runtime


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify Lean 4 runtime with real local proof check.")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON payload.")
    args = parser.parse_args()

    probe = _probe_lean_runtime(get_settings())
    details = probe.get("probe_details", {})
    ok = bool(probe.get("validation_pass", False))
    payload = {
        "lane": "lean4",
        "ok": ok,
        "status": "verified" if ok else "failed",
        "readiness_level": "verified" if ok else ("missing" if not details.get("binary_present") else "installed_but_unverified"),
        "verification_mode": details.get("verification_mode"),
        "verification_exit_code": details.get("verification_exit_code"),
        "summary": details.get("next_action", "Lean runtime verification complete."),
        "remediation_command": details.get("remediation_command", "python scripts/bootstrap_lean4.py --yes"),
    }
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"[lean4] status={payload['status']} readiness={payload['readiness_level']}")
        print(f"summary: {payload['summary']}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
