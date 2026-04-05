# Machine-Ready Runbook (Phase 3N systemd-handoff)

This runbook is the **final Linux deployment handoff** for a persistent machine.

> MCP remains an advanced, non-blocking interoperability lane and is **not required** for core research readiness.

## Python runtime policy (explicit)
- Primary supported runtime: **Python 3.13.x**.
- Project specifier: `>=3.13`.
- Python 3.14 remains an **audit/experimental lane** unless intentionally promoted after full validation.

## Status meanings
- `missing`: dependency is absent or not available on this machine.
- `installed_unverified`: dependency appears present, but runtime proof has not passed.
- `verified`: dependency is present and runtime proof passed.

## Canonical operator flow
1. `make start-here`
2. `make runtime-dashboard`
3. `make bootstrap-core-runtime`
4. `make verify-core-runtime`
5. `make machine-ready`
6. `RUN_ID=<run_id> make confidence-status`
7. `RUN_ID=<run_id> make release-status`

## What is required vs optional
### Required for honest core runtime proof
- Lean 4 formal verifier
- Ollama + `qwen3:8b` baseline worker
- Docker/Open Interpreter bounded execution policy lane

### Optional (recommended on persistent machine)
- systemd helpers in `ops/systemd/`
  - `arn-ollama-ensure.service`
  - `arn-docker-ensure.service`
  - `arn-runtime-health.service`
  - `arn-runtime-health.timer`

## Install/enable optional systemd helpers
Default behavior is **safe dry-run**:

```bash
make install-systemd-helpers
```

Print-only helper directly:

```bash
python scripts/install_systemd_helpers.py
```

Apply changes explicitly:

```bash
python scripts/install_systemd_helpers.py --yes
```

Equivalent explicit commands (printed by the helper):

```bash
sudo install -m 0644 ops/systemd/arn-ollama-ensure.service /etc/systemd/system/arn-ollama-ensure.service
sudo install -m 0644 ops/systemd/arn-docker-ensure.service /etc/systemd/system/arn-docker-ensure.service
sudo install -m 0644 ops/systemd/arn-runtime-health.service /etc/systemd/system/arn-runtime-health.service
sudo install -m 0644 ops/systemd/arn-runtime-health.timer /etc/systemd/system/arn-runtime-health.timer
sudo systemctl daemon-reload
sudo systemctl enable --now arn-ollama-ensure.service
sudo systemctl enable --now arn-docker-ensure.service
sudo systemctl enable --now arn-runtime-health.timer
```

## Final machine-ready validation

```bash
make machine-ready
```

This command refreshes locked-stack artifacts and reports per-lane readiness (`missing`, `installed_unverified`, `verified`) for:
- Lean 4
- Qwen/Ollama (`qwen3:8b`)
- Docker bounded execution

Core is honestly runtime-proven only when machine-ready reports `core_honestly_runtime_proven = true`.
