from __future__ import annotations

import re
from pathlib import Path

from services.config import Settings


def _extract_env_keys_from_text(text: str) -> set[str]:
    return set(re.findall(r"\bARN_[A-Z0-9_]+\b", text))


def test_env_example_covers_settings_flags():
    settings_keys = set(Settings.__dataclass_fields__.keys())
    expected_env = {
        "ARN_DATA_DIR",
        "ARN_LANCE_PATH",
        "ARN_DUCKDB_PATH",
        "ARN_GRAPH_PATH",
        "ARN_GRAPH_BACKEND",
        "ARN_GRAPHITI_URL",
        "ARN_GRAPHITI_API_KEY",
        "ARN_GRAPHITI_GROUP_ID",
        "ARN_GRAPHITI_HEALTH_ENDPOINT",
        "ARN_GRAPHITI_READY_ENDPOINT",
        "ARN_GRAPHITI_EDGES_ENDPOINT",
        "ARN_GRAPHITI_SEARCH_RELATED_ENDPOINT",
        "ARN_GRAPHITI_STRICT_CONTRACT",
        "ARN_MEM0_PATH",
        "ARN_MEM0_USER_ID",
        "ARN_MEM0_PROJECT",
        "ARN_MEM0_ENABLED",
        "ARN_MEM0_STRICT_STARTUP",
        "ARN_MEM0_CONFIG_JSON",
        "ARN_ARTIFACTS_DIR",
        "ARN_LANGFUSE_ENABLED",
        "ARN_USE_REAL_EMBEDDINGS",
        "ARN_EMBED_PROVIDER",
        "ARN_EMBED_MODEL",
        "ARN_OPENAI_EMBED_MODEL",
        "ARN_FALLBACK_EMBED_DIM",
        "ARN_USE_REAL_RERANK",
        "ARN_RERANK_MODEL",
        "ARN_RERANK_MIN_LEXICAL_SCORE",
    }
    assert settings_keys

    env_text = Path(".env.example").read_text(encoding="utf-8")
    env_keys = _extract_env_keys_from_text(env_text)
    missing = expected_env - env_keys
    assert not missing, f"missing in .env.example: {sorted(missing)}"


def test_readme_runbook_includes_required_exact_commands():
    readme = Path("README.md").read_text(encoding="utf-8")
    required = {
        "make install",
        "make run-fallback",
        "make run-real",
        "make test",
        "make validate",
        "make validate-fallback",
        "make validate-real",
        "make ci",
    }
    missing = [cmd for cmd in required if cmd not in readme]
    assert not missing, f"README missing commands: {missing}"


def test_makefile_targets_exist_and_ci_target_wires_core_checks():
    makefile = Path("Makefile").read_text(encoding="utf-8")
    for target in [
        "install:",
        "run-fallback:",
        "run-real:",
        "test:",
        "validate:",
        "validate-fallback:",
        "validate-real:",
        "ci:",
    ]:
        assert target in makefile

    assert "pytest -q" in makefile
    assert "validate_integrations.py --expect fallback" in makefile


def test_ci_workflow_executes_install_test_and_fallback_validation():
    workflow = Path(".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert "run: make install" in workflow
    assert "run: make test" in workflow
    assert "run: make validate-fallback" in workflow


def test_system_architecture_keeps_separated_planes_language():
    architecture = Path("SYSTEM_ARCHITECTURE.md").read_text(encoding="utf-8").lower()
    for phrase in ["retrieval plane", "analytics plane", "graph plane", "memory plane"]:
        assert phrase in architecture
