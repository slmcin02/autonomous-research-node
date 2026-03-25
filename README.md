# autonomous-research-node

Local-first autonomous research node with separated planes:
- Retrieval plane (LanceDB + lexical/rerank fallback)
- Analytics plane (DuckDB)
- Graph plane (Falkor adapter + Graphiti runtime HTTP adapter + explicit fallback)
- Scoped memory plane (Mem0 adapter + explicit fallback)

Baseline assumptions remain:
- **GPU baseline:** GTX 1080 8GB
- **Local worker baseline:** Qwen3-8B
- **Tool execution default:** Docker-bounded executor
- **Open Interpreter:** optional and bounded

## Quickstart

```bash
python -m pip install -e .[dev]
cp .env.example .env
python scripts/ingest_seed_corpus.py
python scripts/smoke_test.py
uvicorn services.api.main:app --reload
```

## Optional integration extras

```bash
python -m pip install -e .[retrieval]
python -m pip install -e .[graph]
python -m pip install -e .[memory]
python -m pip install -e .[causal]
python -m pip install -e .[observability]
python -m pip install -e .[retrieval,graph,memory,causal,observability]
```

## Unified runtime configuration

All runtime flags are now modeled in `services/config.py` and surfaced through diagnostics in `/health` and `scripts/validate_integrations.py`.

### Core paths
- `ARN_DATA_DIR`, `ARN_LANCE_PATH`, `ARN_DUCKDB_PATH`, `ARN_GRAPH_PATH`, `ARN_MEM0_PATH`, `ARN_ARTIFACTS_DIR`

### Retrieval + embeddings + rerank
- `ARN_USE_REAL_EMBEDDINGS`
- `ARN_EMBED_PROVIDER=sentence_transformers|openai`
- `ARN_EMBED_MODEL`
- `ARN_OPENAI_EMBED_MODEL`
- `ARN_FALLBACK_EMBED_DIM`
- `ARN_USE_REAL_RERANK`
- `ARN_RERANK_MODEL`
- `ARN_RERANK_MIN_LEXICAL_SCORE`

### Graph
- `ARN_GRAPH_BACKEND=auto|falkor|graphiti`
- `ARN_GRAPH_PATH`
- `ARN_GRAPHITI_URL`
- `ARN_GRAPHITI_API_KEY`
- `ARN_GRAPHITI_GROUP_ID`
- `ARN_GRAPHITI_HEALTH_ENDPOINT`
- `ARN_GRAPHITI_READY_ENDPOINT`
- `ARN_GRAPHITI_EDGES_ENDPOINT`
- `ARN_GRAPHITI_SEARCH_RELATED_ENDPOINT`
- `ARN_GRAPHITI_STRICT_CONTRACT`

### Memory
- `ARN_MEM0_ENABLED`
- `ARN_MEM0_CONFIG_JSON`
- `ARN_MEM0_STRICT_STARTUP`
- `ARN_MEM0_PROJECT`
- `ARN_MEM0_USER_ID`

### Observability
- `ARN_LANGFUSE_ENABLED`
- `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST`

### Validate-real expectations
- `ARN_VALIDATE_REAL_REQUIRE_RETRIEVAL`
- `ARN_VALIDATE_REAL_REQUIRE_GRAPH`
- `ARN_VALIDATE_REAL_REQUIRE_MEM0`
- `ARN_VALIDATE_REAL_REQUIRE_LANGFUSE`

## How to run in fallback mode

```bash
python -m pip install -e .[dev]
set -a; source env/fallback.env; set +a
make ingest
make validate-fallback
make dev
```

## How to run in mixed mode

```bash
python -m pip install -e .[dev,retrieval,graph]
set -a; source env/mixed.env; set +a
make ingest
python scripts/validate_integrations.py --expect any
make dev
```

## How to run in real mode

```bash
python -m pip install -e .[dev,retrieval,graph,memory,causal,observability]
set -a; source env/real.env; set +a
make validate-real
make dev
```

## How to validate each mode

```bash
# Fallback-only validation (CI-safe)
make validate-fallback

# Real-mode validation hook (requires real deps/services and credentials)
make validate-real

# Any-mode diagnostics with per-plane checks/status
python scripts/validate_integrations.py --expect any
```

`--expect real` uses configurable plane requirements from `ARN_VALIDATE_REAL_REQUIRE_*` so strictness can be tuned while keeping checks explicit.

## Bootstrap profiles

```bash
# fallback|mixed|real
./scripts/bootstrap_dev.sh fallback
./scripts/bootstrap_dev.sh mixed
./scripts/bootstrap_dev.sh real
```

Env profiles:
- `env/fallback.env`
- `env/mixed.env`
- `env/real.env`

## CI/CD

- PR/main CI: `.github/workflows/ci.yml`
  - install dev deps
  - `ruff check`
  - `pytest -q tests/unit tests/e2e`
  - fallback validation (`python scripts/validate_integrations.py --expect fallback`)
- Manual real integration validation: `.github/workflows/validate-real.yml`
  - `workflow_dispatch`
  - full dependency install
  - `--expect real` validation using repo secrets

## API

- `POST /ingest/documents`
- `POST /runs`
- `GET /runs/{run_id}`
- `GET /claims/{claim_id}`
- `POST /tools/execute`
- `GET /health` (includes per-plane mode/status + config diagnostics)

## Implementation status

| component | real | fallback | remaining blocker |
|---|---|---|---|
| DuckDB analytics | DuckDB client in `services/storage/duck.py` | none | none |
| Retrieval dense embeddings | sentence-transformers and OpenAI providers | deterministic local hash embedding | model/API credentials and runtime dependencies |
| Retrieval lexical/rerank | Lance FTS + fusion/rerank | in-memory BM25 + lexical fallback rerank | local runtime/model availability |
| Graph plane | `FalkorGraphAdapter` and `GraphitiRuntimeAdapter` with startup checks | `FallbackGraphAdapter` | reachable graph service + credentials |
| Memory plane | `Mem0Adapter` with strict startup option | `FallbackMemoryAdapter` | Mem0 backend/config and credentials |
| Causal lane | DoWhy + EconML when available | statistical fallback estimators + diagnostics | heavy causal dependencies |
| Observability | Langfuse tracing with explicit credential validation | disabled/no-op | Langfuse host + keys |
