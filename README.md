# autonomous-research-node

Local-first autonomous research node with separated planes:
- Retrieval plane (LanceDB + lexical/rerank fallback)
- Analytics plane (DuckDB)
- Graph plane (Falkor adapter + Graphiti runtime HTTP adapter + explicit fallback)
- Memory plane (Mem0 adapter + explicit fallback)
- Causal plane (DoWhy/EconML + fallback estimators)
- Observability plane (Langfuse + explicit noop fallback)

Baseline assumptions remain:
- **GPU baseline:** GTX 1080 8GB
- **Local worker baseline:** Qwen3-8B
- **Tool execution default:** Docker-bounded executor
- **Open Interpreter:** optional and bounded
- **Python baseline:** 3.13 (3.13.x is the primary supported runtime)

## Python version policy (wave update)

- **Primary supported version:** Python **3.13**
- **Project metadata:** `requires-python = ">=3.13"`
- **CI default lanes:** Python **3.13**
- **Python 3.11:** no longer a supported baseline in this wave
- **Python 3.14 status:** experimental audit lane is enabled; **do not promote baseline** until lint + unit/e2e tests + fallback validation pass cleanly on 3.14 with no dependency blockers.

## Quickstart

```bash
python --version  # should report 3.13.x
python -m pip install -e .[dev]
make ingest
make validate-any
make smoke
make dev
```

## Operational runbook (bootstrap wave)

### Boot fallback mode (local-first, no external runtime required)

```bash
python --version  # should report 3.13.x
python -m pip install -e .[dev]
make boot-fallback
make diagnostics-fallback
make smoke-fallback
```

### Boot mixed mode (fallback + selected real services)

```bash
python --version  # should report 3.13.x
python -m pip install -e .[dev,retrieval,graph]
make boot-mixed
make diagnostics-mixed
make smoke-mixed
```

### Boot real mode (all enabled, external-backed where configured)

```bash
python --version  # should report 3.13.x
python -m pip install -e .[dev,retrieval,graph,memory,causal,observability]
make boot-real
make diagnostics-real
make smoke-real
```

### Stop runtime stack

```bash
make down-stack
```

## Docker compose profiles and startup order

`docker-compose.yml` now exposes profile-oriented startup paths:
- `fallback`: API only with `env/fallback.env`
- `mixed`: API + Redis with `env/mixed.env`
- `real`: API + Redis + Postgres + ClickHouse + Langfuse Web/Worker with `env/real.env`

Startup dependencies are explicit via `depends_on` + health checks for Redis/Postgres/ClickHouse. This keeps local-first fallback fast while enabling richer mixed/real orchestration.

### Graphiti runtime contract support

If Graphiti cannot be containerized in-repo for your environment, use an external Graphiti-compatible runtime and set:
- `ARN_GRAPH_BACKEND=graphiti`
- `ARN_GRAPHITI_URL=https://<your-graphiti-runtime>`
- endpoint overrides as needed:
  - `ARN_GRAPHITI_HEALTH_ENDPOINT`
  - `ARN_GRAPHITI_READY_ENDPOINT`
  - `ARN_GRAPHITI_EDGES_ENDPOINT`
  - `ARN_GRAPHITI_SEARCH_RELATED_ENDPOINT`

Contract checks are enforced via `scripts/validate_integrations.py` and can be made strict with `ARN_GRAPHITI_STRICT_CONTRACT=true`.

## Runtime diagnostics

- `GET /health`
- `GET /diagnostics/runtime`
- `make diagnostics-fallback` / `make diagnostics-mixed` / `make diagnostics-real` (CLI JSON view per mode profile)

Each major plane now reports:
- `mode`
- `backend`
- `status`
- `last_error`
- `blocker`

The diagnostics are designed to answer: **what is real right now vs fallback right now?**

## Validation and smoke

```bash
# CI-safe fallback expectation
make validate-fallback

# Any-mode diagnostics (for fallback/mixed/real visibility)
make validate-any

# Real-mode gating (manual/external deps)
make validate-real

# Python 3.14 promotion-readiness audit (non-baseline lane)
make validate-py314-audit

# End-to-end smoke per mode
make smoke-fallback
make smoke-mixed
make smoke-real
```

The Python 3.14 audit writes `python314-audit.json` and classifies dependency/runtime compatibility as:
- `confirmed_good` (metadata explicitly supports 3.14),
- `uncertain` (package not installed in current environment),
- `blocked` (installed package metadata excludes 3.14 or check failures).

## CI/CD

- PR/main CI: `.github/workflows/ci.yml` (fast lint/unit/e2e + fallback-safe validation)
- Real-mode validation: `.github/workflows/validate-real.yml` (`workflow_dispatch`, gated)
- Python 3.14 audit lane: `.github/workflows/python314-audit.yml` (artifact + step summary, non-blocking while 3.13 remains baseline)

## API

- `POST /ingest/documents`
- `POST /runs`
- `GET /runs/{run_id}`
- `GET /claims/{claim_id}`
- `POST /tools/execute`
- `GET /health`
- `GET /diagnostics/runtime`
