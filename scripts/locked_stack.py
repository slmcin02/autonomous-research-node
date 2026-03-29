from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from services.intake.mcp_server import mcp_capability_manifest, mcp_tool_health_report
from services.stack_contract import build_component_health_matrix, build_cost_governance_report, build_stack_contract_report

DEFAULT_DIR = Path("artifacts") / "locked_stack"


def _write(name: str, payload: list[dict] | dict, output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / name
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def generate(output_dir: Path) -> dict[str, str]:
    paths = {
        "stack_contract_report.json": _write("stack_contract_report.json", build_stack_contract_report(), output_dir),
        "component_health_matrix.json": _write("component_health_matrix.json", build_component_health_matrix(), output_dir),
        "cost_governance_report.json": _write("cost_governance_report.json", build_cost_governance_report(), output_dir),
        "mcp_capability_manifest.json": _write("mcp_capability_manifest.json", mcp_capability_manifest(), output_dir),
        "mcp_tool_health_report.json": _write("mcp_tool_health_report.json", mcp_tool_health_report(), output_dir),
    }
    return {name: str(path) for name, path in paths.items()}


def _load(path: Path) -> dict | list:
    return json.loads(path.read_text(encoding="utf-8"))


def inspect(report_name: str, output_dir: Path) -> int:
    path = output_dir / report_name
    if not path.exists():
        generate(output_dir)
    print(json.dumps(_load(path), indent=2))
    return 0


def validate(output_dir: Path) -> int:
    generate(output_dir)
    checks: list[tuple[bool, str]] = []

    stack = _load(output_dir / "stack_contract_report.json")
    checks.append((isinstance(stack, list) and len(stack) >= 10, "stack contract must include locked components"))

    health = _load(output_dir / "component_health_matrix.json")
    checks.append((isinstance(health, list) and all("current_status" in row for row in health), "component health matrix shape"))

    cost = _load(output_dir / "cost_governance_report.json")
    qwen35 = [row for row in cost if row.get("component_name") == "Qwen3.5-9B branch"]
    checks.append((bool(qwen35 and qwen35[0].get("default_enabled") is False), "Qwen3.5-9B must be disabled by default"))

    mcp_manifest = _load(output_dir / "mcp_capability_manifest.json")
    checks.append((mcp_manifest.get("transport") == "stdio", "MCP transport should be stdio-first"))

    mcp_health = _load(output_dir / "mcp_tool_health_report.json")
    checks.append((bool(mcp_health.get("disabled_state_clarity")), "MCP disabled state clarity"))

    payload = {"ok": all(ok for ok, _ in checks), "checks": [{"ok": ok, "message": msg} for ok, msg in checks]}
    print(json.dumps(payload, indent=2))
    return 0 if payload["ok"] else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Locked stack contract and MCP audit tools")
    parser.add_argument(
        "command",
        choices=[
            "generate",
            "inspect-stack-contract",
            "inspect-component-health",
            "inspect-cost-governance",
            "inspect-mcp-health",
            "validate-locked-stack",
        ],
    )
    parser.add_argument("--output-dir", default=str(DEFAULT_DIR))
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    if args.command == "generate":
        print(json.dumps(generate(output_dir), indent=2))
        return 0
    if args.command == "inspect-stack-contract":
        return inspect("stack_contract_report.json", output_dir)
    if args.command == "inspect-component-health":
        return inspect("component_health_matrix.json", output_dir)
    if args.command == "inspect-cost-governance":
        return inspect("cost_governance_report.json", output_dir)
    if args.command == "inspect-mcp-health":
        return inspect("mcp_tool_health_report.json", output_dir)
    if args.command == "validate-locked-stack":
        return validate(output_dir)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
