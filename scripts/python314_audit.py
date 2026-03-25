#!/usr/bin/env python3
"""Python 3.14 compatibility audit runner.

Runs a non-blocking compatibility audit lane and writes machine-readable JSON output.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tomllib
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from importlib import metadata
from pathlib import Path
from typing import Any

from packaging.requirements import Requirement
from packaging.specifiers import InvalidSpecifier, SpecifierSet

TARGET_PYTHON = "3.14"
DEFAULT_OUTPUT = "python314-audit-report.json"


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


def build_report(repo_root: Path, output_json: Path) -> dict[str, Any]:
    artifact_dir = output_json.parent
    artifact_dir.mkdir(parents=True, exist_ok=True)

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

    summary = {
        "confirmed_good": sum(1 for d in all_deps if d["classification"] == "confirmed_good"),
        "uncertain": len(uncertain_deps),
        "blocked": len(blocked_deps),
    }

    report: dict[str, Any] = {
        "generated_at_utc": datetime.now(UTC).isoformat(),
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
        "blockers": blockers,
        "promotion_recommendation": "keep_python_3_13" if blockers or uncertain_deps else "candidate_for_python_3_14",
    }

    output_json.write_text(json.dumps(report, indent=2) + "\n")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Python 3.14 compatibility audit lane")
    parser.add_argument("--output", default=DEFAULT_OUTPUT, help="Path to JSON report output")
    args = parser.parse_args()

    output_json = Path(args.output)
    report = build_report(Path.cwd(), output_json)

    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
