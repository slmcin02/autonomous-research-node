from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tomllib
from dataclasses import asdict, dataclass
from importlib import metadata
from pathlib import Path
from typing import Any

from packaging.requirements import Requirement


@dataclass
class DependencyStatus:
    requirement: str
    package: str
    installed_version: str | None
    requires_python: str | None
    status: str
    reason: str


def _is_py314_compatible(requires_python: str | None) -> tuple[bool, str]:
    if not requires_python:
        return False, "requires-python metadata missing"

    try:
        from packaging.specifiers import SpecifierSet
    except Exception as exc:  # pragma: no cover
        return False, f"failed to parse requires-python: {exc}"

    spec = SpecifierSet(requires_python)
    if "3.14" in spec:
        return True, "metadata includes Python 3.14"
    return False, f"metadata excludes Python 3.14 ({requires_python})"


def _audit_dependencies(pyproject_path: Path) -> dict[str, list[DependencyStatus]]:
    data = tomllib.loads(pyproject_path.read_text())
    project = data.get("project", {})
    base_deps = project.get("dependencies", [])
    extras = project.get("optional-dependencies", {})

    categories: dict[str, list[DependencyStatus]] = {
        "confirmed_good": [],
        "uncertain": [],
        "blocked": [],
    }

    def classify(requirement_str: str, group: str) -> None:
        req = Requirement(requirement_str)
        pkg_name = req.name
        try:
            dist = metadata.distribution(pkg_name)
            version = dist.version
            requires_python = dist.metadata.get("Requires-Python")
            compatible, reason = _is_py314_compatible(requires_python)
            if compatible:
                status = "confirmed_good"
            else:
                status = "blocked"
            categories[status].append(
                DependencyStatus(
                    requirement=f"[{group}] {requirement_str}",
                    package=pkg_name,
                    installed_version=version,
                    requires_python=requires_python,
                    status=status,
                    reason=reason,
                )
            )
        except metadata.PackageNotFoundError:
            categories["uncertain"].append(
                DependencyStatus(
                    requirement=f"[{group}] {requirement_str}",
                    package=pkg_name,
                    installed_version=None,
                    requires_python=None,
                    status="uncertain",
                    reason="package not installed in current environment",
                )
            )

    for dep in base_deps:
        classify(dep, "base")
    for extra_name, deps in extras.items():
        for dep in deps:
            classify(dep, f"extra:{extra_name}")

    return categories


def _run_command(name: str, cmd: list[str], env: dict[str, str] | None = None) -> dict[str, Any]:
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)

    proc = subprocess.run(cmd, capture_output=True, text=True, env=merged_env)
    return {
        "name": name,
        "command": " ".join(cmd),
        "exit_code": proc.returncode,
        "ok": proc.returncode == 0,
        "stdout": proc.stdout,
        "stderr": proc.stderr,
        "blocker": None if proc.returncode == 0 else (proc.stderr.strip() or proc.stdout.strip() or "unknown failure"),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Python 3.14 promotion-readiness audit")
    parser.add_argument("--run-checks", action="store_true", help="Run lint/test/fallback checks in this interpreter")
    parser.add_argument("--output", default="python314-audit.json", help="Path to JSON output")
    args = parser.parse_args()

    if sys.version_info < (3, 13):
        raise SystemExit("Python 3.13+ is required for python314_audit.py")

    pyproject_path = Path(__file__).resolve().parents[1] / "pyproject.toml"
    categories = _audit_dependencies(pyproject_path)

    checks: list[dict[str, Any]] = []
    if args.run_checks:
        checks.append(_run_command("lint", ["ruff", "check", "services", "tests", "scripts"]))
        checks.append(_run_command("tests", ["pytest", "-q", "tests/unit", "tests/e2e"]))
        checks.append(
            _run_command(
                "validate_fallback",
                ["python", "scripts/validate_integrations.py", "--expect", "fallback"],
                env={
                    "ARN_USE_REAL_EMBEDDINGS": "false",
                    "ARN_USE_REAL_RERANK": "false",
                    "ARN_GRAPH_BACKEND": "auto",
                    "ARN_GRAPH_PATH": "./data/graph/fallback",
                    "ARN_MEM0_ENABLED": "false",
                    "ARN_LANGFUSE_ENABLED": "false",
                },
            )
        )

    payload = {
        "policy": {
            "official_baseline": "3.13",
            "promotion_candidate": "3.14",
            "promotion_rule": "Promote only after clean lint+tests+fallback validation on Python 3.14",
        },
        "runtime": {
            "python_version": sys.version.split()[0],
            "interpreter": sys.executable,
            "is_314_runtime": sys.version_info[:2] == (3, 14),
        },
        "checks": checks,
        "dependencies": {k: [asdict(item) for item in v] for k, v in categories.items()},
    }

    output_path = Path(args.output)
    output_path.write_text(json.dumps(payload, indent=2))
    print(json.dumps(payload, indent=2))

    blocked_count = len(categories["blocked"])
    failed_checks = [check for check in checks if not check["ok"]]
    if failed_checks or blocked_count > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
