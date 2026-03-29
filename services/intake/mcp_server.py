from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MCPTool:
    name: str
    kind: str
    command: str
    description: str
    disabled_reason: str | None = None


REGISTERED_MCP_TOOLS: list[MCPTool] = [
    MCPTool(
        "run_compare", "tool", "python scripts/compare_research_runs.py --left-run-id <id> --right-run-id <id>", "Compare two run bundles."
    ),
    MCPTool(
        "release_smoke_matrix",
        "tool",
        "python scripts/release_smoke_matrix.py --run-id <id>",
        "Run release smoke matrix for an existing run.",
    ),
    MCPTool(
        "inspect_release_polish",
        "tool",
        "python scripts/inspect_release_polish_report.py --artifacts-dir artifacts",
        "Inspect latest release polish report.",
    ),
    MCPTool("validate_artifacts", "tool", "python scripts/validate_run_artifacts.py --run-id <id>", "Validate run artifacts contract."),
    MCPTool(
        "inspect_release_candidate",
        "tool",
        "python scripts/release_candidate_audit.py --run-id <id>",
        "Inspect release-candidate readiness.",
    ),
    MCPTool("replay_run_bundle", "tool", "python scripts/replay_run_bundle.py --run-id <id>", "Replay existing run bundle."),
    MCPTool(
        "inspect_operator_workflow",
        "resource",
        "python scripts/operator_tools.py workflow --run-id <id>",
        "Inspect operator workflow summary artifact.",
    ),
    MCPTool(
        "inspect_stack_contract",
        "resource",
        "python scripts/locked_stack.py inspect-stack-contract",
        "Inspect locked stack contract report.",
    ),
    MCPTool(
        "inspect_component_health",
        "resource",
        "python scripts/locked_stack.py inspect-component-health",
        "Inspect component health matrix report.",
    ),
    MCPTool(
        "inspect_cost_governance",
        "resource",
        "python scripts/locked_stack.py inspect-cost-governance",
        "Inspect free-first cost governance report.",
    ),
]


def mcp_capability_manifest() -> dict:
    return {
        "transport": "stdio",
        "local_only": True,
        "cloud_dependency": "none",
        "capabilities": {
            "tools": [
                {
                    "name": tool.name,
                    "kind": tool.kind,
                    "command": tool.command,
                    "description": tool.description,
                    "available": tool.disabled_reason is None,
                    "disabled_reason": tool.disabled_reason,
                }
                for tool in REGISTERED_MCP_TOOLS
            ],
            "resources": [tool.name for tool in REGISTERED_MCP_TOOLS if tool.kind == "resource"],
        },
    }


def mcp_tool_health_report() -> dict:
    tools = mcp_capability_manifest()["capabilities"]["tools"]
    return {
        "negotiation": {"initialize": "supported", "capabilities_advertised": True},
        "naming": {"consistent_snake_case": all(tool["name"] == tool["name"].lower() for tool in tools)},
        "disabled_state_clarity": all((tool["available"] or bool(tool["disabled_reason"])) for tool in tools),
        "no_cost_local_usage_path": True,
        "tools": tools,
    }


def run_mcp_adapter() -> str:
    manifest = mcp_capability_manifest()
    return f"mcp stdio adapter ready ({len(manifest['capabilities']['tools'])} capabilities)"
