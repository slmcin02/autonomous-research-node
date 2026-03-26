# AGENTS.md (Codex execution guide)

## Scope
This file applies to the entire repository.

## Python baseline policy
- Primary baseline: **Python 3.13**
- Project metadata requires Python `>=3.13`
- Python 3.11 compatibility is not a maintained target in this wave
- Python 3.14 is tracked in a non-blocking **audit lane** and remains experimental until fully validated

## Install commands
- Base dev install:
  - `python --version` (expect `3.13.x`)
  - `python -m pip install -e .[dev]`
- Optional integration bundles:
  - `python -m pip install -e .[retrieval]`
  - `python -m pip install -e .[graph]`
  - `python -m pip install -e .[memory]`
  - `python -m pip install -e .[causal]`
  - `python -m pip install -e .[observability]`
  - `python -m pip install -e .[retrieval,graph,memory,causal,observability]`

## Test commands
- Full suite: `make test`
- Real/fallback integration behavior: `pytest -q tests/unit/test_real_integrations.py tests/e2e/test_integration_modes.py`
- Retrieval quality: `pytest -q tests/unit/test_retrieval_quality.py`
- Startup/config hardening: `pytest -q tests/unit/test_hardening_wave4.py`
- End-to-end fallback research cycle: `pytest -q tests/e2e/test_research_cycle_fallback.py`

## Validation commands
- Fallback-safe validation: `make validate-fallback`
- Real-mode validation hook (requires external deps/services): `make validate-real`
- Any-mode local diagnostics: `python scripts/validate_integrations.py --expect any`
- Full fallback research run: `python scripts/run_research_cycle.py --query "What is the causal impact of treatment on outcomes?" --project-id fallback-wave`
- Inspect run artifacts: `python scripts/inspect_research_run.py --run-id <run_id> --artifacts-dir artifacts`
- Python 3.14 audit report: `python scripts/python314_audit.py --output python314-audit-report.json`
- Fast eval harness: `make eval-fast`
- Full eval harness: `make eval-full`
- Regression checks: `make eval-regression`
- Eval summary: `make eval-summary`

## Architecture rules (do not break)
1. Keep separated planes explicit: retrieval, analytics, graph, memory, causal, observability.
2. Keep fallback adapters available for local-first operation.
3. Do not silently claim real mode; mode/status must be explicit in diagnostics.
4. Preserve Docker-bounded executor default behavior (`services/exec/docker_runner.py`).
5. Keep Open Interpreter optional and bounded (`services/exec/oi_bridge.py`).
6. Keep practical baseline assumptions in docs: GTX 1080 8GB, Qwen3-8B local worker.

## File map
- API / wiring: `services/api/`
- Settings and runtime flags: `services/config.py`
- Orchestrator graph and nodes: `services/orchestrator/`
- Retrieval plane: `services/retrieval/`, `services/storage/lancedb_store.py`
- Graph plane: `services/storage/graphiti_client.py`
- Memory plane: `services/storage/mem0_client.py`
- Observability plane: `services/observability/`
- Validation/bootstrap scripts: `scripts/`
- Tests: `tests/`
- CI workflows: `.github/workflows/`

## Real vs fallback mode
- **Fallback mode** is expected when optional deps/services are unavailable.
- **Real mode** requires explicit dependencies, env vars, and reachable services.
- Check `mode` + `status` fields via:
  - `/health`
  - `python scripts/validate_integrations.py --expect any`

## Future PR rules
- Preserve API surface and Makefile targets.
- Preserve separated-plane architecture and explicit mode reporting.
- Keep docs honest: if a path is fallback, say fallback; if real path is conditional, list blockers.
- Add/adjust tests for both fallback-path and real-path behavior.
- Keep CI fallback-safe and fast; gate real-mode validation behind manual trigger.

## Before opening a PR
Run these commands locally (in order) and include outcomes in your PR:
1. `python -m pip install -e .[dev]`
2. `ruff check services tests scripts`
3. `pytest -q tests/unit tests/e2e`
4. `make validate-fallback`
5. `python scripts/validate_integrations.py --expect any`
6. `make eval-fast`
7. `make eval-regression`
8. If you are intentionally validating real mode: `make validate-real`
