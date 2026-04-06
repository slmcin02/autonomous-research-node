# Self-Hosted Target-Machine Validation

This repository includes a dedicated self-hosted workflow:

- Workflow: `.github/workflows/self-hosted-machine-ready.yml`
- Trigger: manual (`workflow_dispatch`)
- Runner requirement: `self-hosted` + `linux`

## Why this exists

GitHub-hosted runners cannot honestly prove local target runtime lanes (Lean 4, Ollama `qwen3:8b`, Docker/Open Interpreter bounded execution).

This workflow is for a real target machine where those dependencies actually exist and can be verified.

## What it runs

1. `make install-locked-full`
2. `make start-here`
3. `make runtime-dashboard`
4. `make bootstrap-core-runtime`
5. `make verify-core-runtime`
6. `make machine-ready`
7. `make validate-real-runtime`

Artifacts from each step plus `artifacts/locked_stack/` are uploaded for inspection.

## Pass/fail semantics

- If the machine truly satisfies runtime lanes, proofs move to verified.
- If Lean/Ollama/Docker are missing or broken, outputs stay partial/missing and the workflow fails honestly.
- MCP remains advanced/non-blocking and does not block core readiness.
