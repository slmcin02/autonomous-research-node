from __future__ import annotations

from pathlib import Path


def test_lock_files_exist_and_reference_python313() -> None:
    dev_lock = Path("requirements/py313-dev-lock.txt")
    full_lock = Path("requirements/py313-all-extras-lock.txt")
    assert dev_lock.exists()
    assert full_lock.exists()
    assert "pip-compile" in dev_lock.read_text(encoding="utf-8")
    assert "pip-compile" in full_lock.read_text(encoding="utf-8")


def test_self_hosted_machine_ready_workflow_shape() -> None:
    workflow = Path(".github/workflows/self-hosted-machine-ready.yml").read_text(encoding="utf-8")
    assert "workflow_dispatch" in workflow
    assert "runs-on: [self-hosted, linux]" in workflow
    assert "make machine-ready" in workflow
    assert "make verify-core-runtime" in workflow
    assert "make validate-real-runtime" in workflow


def test_python_policy_preserved_primary_313_audit_314() -> None:
    readme = Path("README.md").read_text(encoding="utf-8")
    policy_doc = Path("docs/REPRODUCIBLE_ENVIRONMENT_LOCKING.md").read_text(encoding="utf-8")
    assert "Python **3.13.x** is primary" in readme
    assert "Python 3.14" in readme
    assert "Primary supported runtime: **Python 3.13.x**" in policy_doc
    assert "Python 3.14 remains **audit/experimental**" in policy_doc


def test_stale_phase_specific_free_mode_label_removed() -> None:
    stack_contract = Path("services/stack_contract.py").read_text(encoding="utf-8")
    assert '"assessment": "free_mode_runtime_proof"' in stack_contract
    assert "phase_3h_free_mode_runtime_proof" not in stack_contract


def test_readme_top_level_commands_match_operator_path() -> None:
    readme = Path("README.md").read_text(encoding="utf-8")
    for cmd in [
        "make start-here",
        "make runtime-dashboard",
        "make bootstrap-core-runtime",
        "make verify-core-runtime",
        "make machine-ready",
    ]:
        assert cmd in readme


def test_mcp_non_blocking_classification_preserved() -> None:
    locked_stack = Path("scripts/locked_stack.py").read_text(encoding="utf-8")
    assert '"required_status": "advanced_optional"' in locked_stack
    assert '"runtime_gate_classification": "advanced_non_blocking"' in locked_stack
    assert '"blocks_core_readiness": False' in locked_stack
