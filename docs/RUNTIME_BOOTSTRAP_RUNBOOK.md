# Runtime Bootstrap Runbook (Final Operator Pass)

This is the canonical operator flow for **core research readiness**.

> MCP is an advanced interoperability lane and remains **non-blocking** for core readiness.

## Status meanings
- `missing`: runtime dependency is not installed/reachable.
- `installed_unverified`: dependency appears installed, but runtime proof has not passed yet.
- `verified`: dependency is installed/reachable and runtime proof passed.

## Exact command order
1. `make start-here`
2. `make runtime-dashboard`
3. `make bootstrap-core-runtime`
4. `make verify-core-runtime`
5. `make machine-ready`
6. `RUN_ID=<run_id> make confidence-status`
7. `RUN_ID=<run_id> make release-status`

## Bootstrap commands (manual, explicit)
- Lean 4: `python scripts/bootstrap_lean4.py --yes`
- Ollama + qwen3:8b: `python scripts/bootstrap_qwen_ollama.py --yes`
- Docker bounded execution: `python scripts/bootstrap_docker_runtime.py --yes`

## Verify commands
- Lean 4: `python scripts/verify_lean_runtime.py --json`
- Qwen/Ollama: `python scripts/verify_qwen_runtime.py --json`
- Docker bounded execution: `python scripts/verify_docker_runtime.py --json`

## Refresh locked-stack artifacts
- `python scripts/locked_stack.py runtime-dashboard`

## Final core readiness check
- `make runtime-dashboard`
- `make validate-free-mode-runtime`

Core is honestly runtime-proven only when dashboard shows:
- `core_partial_count = 0`
- `core_blocked_count = 0`
- `core_honestly_runtime_proven = true`
