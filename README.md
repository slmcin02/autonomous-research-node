# autonomous-research-node

Local-first autonomous research node with separated planes:
- Retrieval plane (LanceDB)
- Analytics plane (DuckDB)
- Graph plane (Falkor adapter + Graphiti runtime HTTP adapter)
- Scoped memory plane (Mem0 adapter)

## Quickstart

```bash
python -m pip install -e .[dev]
python scripts/ingest_seed_corpus.py
python scripts/smoke_test.py
uvicorn services.api.main:app --reload
```

## Optional integration extras

```bash
# Retrieval (LanceDB + sentence-transformers + optional OpenAI embeddings provider)
python -m pip install -e .[retrieval]

# Graph (FalkorDB/RedisGraph client)
python -m pip install -e .[graph]

# Memory (Mem0)
python -m pip install -e .[memory]

# Causal (DoWhy + EconML)
python -m pip install -e .[causal]

# Observability (Langfuse)
python -m pip install -e .[observability]

# Full real integrations bundle
python -m pip install -e .[retrieval,graph,memory,causal,observability]
```

## Runtime flags

- `ARN_USE_REAL_EMBEDDINGS=true` enables real embedding providers.
- `ARN_EMBED_PROVIDER=sentence_transformers|openai` chooses embedding backend.
- `ARN_OPENAI_EMBED_MODEL=text-embedding-3-large` selects OpenAI embedding model.
- `ARN_GRAPH_BACKEND=auto|falkor|graphiti` chooses graph backend preference order.
- `ARN_GRAPH_PATH=redis://...` enables real FalkorDB graph adapter.
- `ARN_GRAPHITI_URL=http://localhost:8080` enables real Graphiti runtime adapter.
- `ARN_GRAPHITI_API_KEY=...` sets Graphiti bearer token.
- `ARN_MEM0_ENABLED=true` enables real Mem0 adapter.
- `ARN_MEM0_CONFIG_JSON='{"vector_store": ...}'` overrides Mem0 config at runtime.
- `ARN_LANGFUSE_ENABLED=true` enables Langfuse tracing.

## API

- `POST /ingest/documents`
- `POST /runs`
- `GET /runs/{run_id}`
- `GET /claims/{claim_id}`
- `POST /tools/execute`

## Implementation status

| component | real | fallback | remaining blocker |
|---|---|---|---|
| DuckDB analytics | DuckDB client in `services/storage/duck.py` | none | none |
| Retrieval dense embeddings | sentence-transformers and OpenAI providers (`ARN_USE_REAL_EMBEDDINGS=true`) | deterministic local hash embedding | model/API credentials and runtime dependencies |
| Retrieval lexical | LanceDB FTS index/query with normalized lexical query | in-memory BM25 lexical retrieval | Lance FTS capability in local runtime |
| Retrieval fusion/rerank | RRF fusion + cross-encoder rerank with score validation | lexical-weighted fallback rerank | cross-encoder model availability |
| Graph plane | `FalkorGraphAdapter` and `GraphitiRuntimeAdapter` (`ARN_GRAPH_BACKEND=graphiti`) | `FallbackGraphAdapter` (in-memory) | reachable Graphiti runtime URL and credentials |
| Memory plane | `Mem0Adapter` (`ARN_MEM0_ENABLED=true`) with JSON/env config loading | `FallbackMemoryAdapter` (in-memory) | Mem0 backend/config and credentials |
| Causal lane | DoWhy + EconML execution paths with richer diagnostics | statistical fallback estimators | heavy causal dependencies not always installed |
| Observability | Langfuse run + node event coverage across orchestrator | no-op via disabled flag | Langfuse host + keys |

## Local run commands

```bash
# Start API server
make dev

# Seed corpus
make ingest

# Smoke test
make smoke
```

## Test commands

```bash
# Full test suite
make test

# Integration mode coverage
pytest -q tests/unit/test_real_integrations.py tests/e2e/test_integration_modes.py

# Retrieval quality checks
pytest -q tests/unit/test_retrieval_quality.py
```
