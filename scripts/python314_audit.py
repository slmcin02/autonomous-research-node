#!/usr/bin/env python3
"""Python 3.14 compatibility audit runner.

Runs a non-blocking compatibility audit lane and writes machine-readable JSON output.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - local tooling fallback
    import tomli as tomllib
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path
from typing import Any

from packaging.requirements import Requirement
from packaging.specifiers import InvalidSpecifier, SpecifierSet

TARGET_PYTHON = "3.14"
DEFAULT_OUTPUT = "python314-audit-report.json"
DEFAULT_EXTRA_GROUPS = ["retrieval", "graph", "memory", "causal", "observability"]


@dataclass
class CommandResult:
    command: str
    returncode: int
    status: str
    output_file: str


def _run_command(command: str, output_path: Path) -> CommandResult:
    completed = subprocess.run(command, shell=True, text=True, capture_output=True)
    output_path.write_text(completed.stdout + completed.stderr)
    return CommandResult(
        command=command,
        returncode=completed.returncode,
        status="pass" if completed.returncode == 0 else "fail",
        output_file=str(output_path),
    )


def _normalize_dist_name(requirement_name: str) -> str:
    return requirement_name.replace("-", "_").lower()


def _classify_requires_python(specifier: str | None) -> tuple[str, str]:
    if not specifier:
        return ("uncertain", "distribution has no Requires-Python metadata")
    try:
        parsed = SpecifierSet(specifier)
    except InvalidSpecifier:
        return ("uncertain", f"invalid Requires-Python metadata: {specifier!r}")

    if parsed.contains(TARGET_PYTHON, prereleases=True):
        return ("confirmed_good", f"Requires-Python {specifier!r} allows {TARGET_PYTHON}")
    return ("blocked", f"Requires-Python {specifier!r} excludes {TARGET_PYTHON}")


def _get_dist_metadata(requirement_name: str) -> tuple[str | None, str | None, str | None]:
    dist_key = _normalize_dist_name(requirement_name)
    for dist in metadata.distributions():
        name = (dist.metadata.get("Name") or "").strip()
        if _normalize_dist_name(name) == dist_key:
            requires_python = dist.metadata.get("Requires-Python")
            return (name, dist.version, requires_python)
    return (None, None, None)


def _parse_project_requirements(pyproject_path: Path) -> dict[str, Any]:
    project = tomllib.loads(pyproject_path.read_text())["project"]
    dependencies = [Requirement(item).name for item in project.get("dependencies", [])]

    optional: dict[str, list[str]] = {}
    for group, reqs in project.get("optional-dependencies", {}).items():
        optional[group] = [Requirement(item).name for item in reqs]

    return {
        "dependencies": sorted(set(dependencies)),
        "optional_dependencies": {k: sorted(set(v)) for k, v in sorted(optional.items())},
    }


def _classify_dependency(requirement_name: str) -> dict[str, Any]:
    installed_name, version, requires_python = _get_dist_metadata(requirement_name)
    if installed_name is None:
        return {
            "name": requirement_name,
            "installed": False,
            "classification": "uncertain",
            "reason": "not installed in this audit environment",
        }

    classification, reason = _classify_requires_python(requires_python)
    return {
        "name": installed_name,
        "installed": True,
        "version": version,
        "requires_python": requires_python,
        "classification": classification,
        "reason": reason,
    }


def _extract_failing_package(log_path: Path) -> str | None:
    if not log_path.exists():
        return None
    text = log_path.read_text(errors="ignore")
    patterns = [
        r"No matching distribution found for ([^\s]+)",
        r"Could not find a version that satisfies the requirement ([^\s]+)",
        r"ERROR:\s+([^\n]+)",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            value = match.group(1).strip()
            return value.split(";")[0].strip()
    return None


def _group_runtime_commands(group: str) -> list[str]:
    runtime_checks = {
        "retrieval": [
            "python -c \"import lancedb, pyarrow, sentence_transformers, openai; import services.retrieval.embeddings\"",
        ],
        "graph": [
            "python -c \"import redis; import services.storage.graphiti_client\"",
        ],
        "memory": [
            "python -c \"import mem0; import services.storage.mem0_client\"",
        ],
        "causal": [
            "python -c \"import pandas, dowhy, econml; import services.causal.dowhy_runner, services.causal.econml_runner\"",
        ],
        "observability": [
            "python -c \"import langfuse; import services.observability.langfuse_client\"",
        ],
    }
    return runtime_checks.get(group, [])


def _audit_optional_group(group: str, artifact_dir: Path) -> dict[str, Any]:
    install_log = artifact_dir / f"python314-extra-{group}-install.log"
    install = _run_command(f"python -m pip install -e .[{group}]", install_log)

    runtime_results: list[dict[str, Any]] = []
    blockers: list[str] = []
    failing_package = None
    if install.returncode != 0:
        failing_package = _extract_failing_package(install_log)
        blockers.append(
            f"pip install failed for extra group '{group}'"
            + (f" (package: {failing_package})" if failing_package else "")
        )
        status = "blocked"
    else:
        runtime_statuses = []
        for idx, command in enumerate(_group_runtime_commands(group), start=1):
            output = artifact_dir / f"python314-extra-{group}-runtime-{idx}.log"
            result = _run_command(command, output)
            runtime_results.append(asdict(result))
            runtime_statuses.append(result.returncode)
            if result.returncode != 0:
                blockers.append(f"runtime step {idx} failed for '{group}'")

        if runtime_statuses and any(code != 0 for code in runtime_statuses):
            status = "blocked"
        elif runtime_statuses:
            status = "confirmed_good"
        else:
            status = "uncertain"
            blockers.append(f"no runtime validation steps configured for '{group}'")

    return {
        "group": group,
        "status": status,
        "coverage": "install_plus_import_smoke",
        "install": asdict(install),
        "runtime_steps": runtime_results,
        "blockers": blockers,
        "failing_package": failing_package,
    }


def build_report(
    repo_root: Path,
    output_json: Path,
    *,
    extras: list[str],
    skip_core_checks: bool = False,
) -> dict[str, Any]:
    artifact_dir = output_json.parent
    artifact_dir.mkdir(parents=True, exist_ok=True)

    command_results: dict[str, CommandResult] = {}
    if not skip_core_checks:
        command_results = {
            "lint": _run_command("ruff check services tests scripts", artifact_dir / "python314-lint.log"),
            "tests": _run_command("pytest -q tests/unit tests/e2e", artifact_dir / "python314-tests.log"),
            "validate_fallback": _run_command(
                "python scripts/validate_integrations.py --expect fallback",
                artifact_dir / "python314-validate-fallback.log",
            ),
        }

    requirements = _parse_project_requirements(repo_root / "pyproject.toml")

    core_dependency_report = [_classify_dependency(name) for name in requirements["dependencies"]]

    optional_reports: dict[str, list[dict[str, Any]]] = {}
    for group, deps in requirements["optional_dependencies"].items():
        optional_reports[group] = [_classify_dependency(name) for name in deps]

    extras_audit: dict[str, dict[str, Any]] = {}
    for group in extras:
        if group not in requirements["optional_dependencies"]:
            extras_audit[group] = {
                "group": group,
                "status": "blocked",
                "coverage": "invalid_group",
                "install": None,
                "runtime_steps": [],
                "blockers": [f"optional dependency group '{group}' not found in pyproject.toml"],
                "failing_package": None,
            }
            continue
        extras_audit[group] = _audit_optional_group(group, artifact_dir)

    blockers = []
    for check_name, result in command_results.items():
        if result.returncode != 0:
            blockers.append(f"{check_name} failed")

    all_deps = core_dependency_report + [item for values in optional_reports.values() for item in values]
    blocked_deps = [d for d in all_deps if d["classification"] == "blocked"]
    uncertain_deps = [d for d in all_deps if d["classification"] == "uncertain"]

    if blocked_deps:
        blockers.append(f"{len(blocked_deps)} dependencies currently block Python {TARGET_PYTHON}")
    if uncertain_deps:
        blockers.append(f"{len(uncertain_deps)} dependencies are still uncertain for Python {TARGET_PYTHON}")

    extra_status_counts = {
        "confirmed_good": sum(1 for v in extras_audit.values() if v["status"] == "confirmed_good"),
        "uncertain": sum(1 for v in extras_audit.values() if v["status"] == "uncertain"),
        "blocked": sum(1 for v in extras_audit.values() if v["status"] == "blocked"),
    }
    extras_blockers = [
        f"optional extra '{group}' is {result['status']}: {'; '.join(result['blockers'])}"
        for group, result in extras_audit.items()
        if result["status"] != "confirmed_good"
    ]
    blockers.extend(extras_blockers)

    summary = {
        "confirmed_good": sum(1 for d in all_deps if d["classification"] == "confirmed_good"),
        "uncertain": len(uncertain_deps),
        "blocked": len(blocked_deps),
    }

    recommendation = "keep_python_3_13"
    if not blockers and not uncertain_deps and extra_status_counts["blocked"] == 0 and extra_status_counts["uncertain"] == 0:
        recommendation = "ready_to_consider_python_3_14"

    report: dict[str, Any] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "audit_lane": {
            "target_python": TARGET_PYTHON,
            "official_baseline": "3.13",
            "status": "experimental_non_blocking",
        },
        "checks": {key: asdict(value) for key, value in command_results.items()},
        "dependency_classification": {
            "core": core_dependency_report,
            "optional": optional_reports,
            "summary": summary,
        },
        "optional_extras_audit": {
            "requested_groups": extras,
            "results": extras_audit,
            "summary": extra_status_counts,
        },
        "blockers": blockers,
        "promotion_recommendation": recommendation,
    }

    output_json.write_text(json.dumps(report, indent=2) + "\n")
    return report


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run Python 3.14 compatibility audit lane")
    parser.add_argument("--output", default=DEFAULT_OUTPUT, help="Path to JSON report output")
    parser.add_argument(
        "--extras",
        default=",".join(DEFAULT_EXTRA_GROUPS),
        help="Comma-separated optional dependency groups to audit individually",
    )
    parser.add_argument(
        "--skip-core-checks",
        action="store_true",
        help="Skip lint/tests/fallback checks and run optional-extra audit only",
    )
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    output_json = Path(args.output)
    extras = [item.strip() for item in args.extras.split(",") if item.strip()]
    report = build_report(Path.cwd(), output_json, extras=extras, skip_core_checks=args.skip_core_checks)

    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
