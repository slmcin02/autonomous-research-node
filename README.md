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

- `ARN_USE_REAL_EMBEDDINGS=true` enables real embedding providers (default is now `true`; fallback still auto-applies if dependencies are unavailable).
- `ARN_EMBED_PROVIDER=sentence_transformers|openai` chooses embedding backend.
- `ARN_EMBED_MODEL=sentence-transformers/all-mpnet-base-v2` selects the sentence-transformers embedding model.
- `ARN_OPENAI_EMBED_MODEL=text-embedding-3-large` selects OpenAI embedding model.
- `ARN_GRAPH_BACKEND=auto|falkor|graphiti` chooses graph backend preference order.
- `ARN_GRAPH_PATH=redis://...` enables real FalkorDB graph adapter.
- `ARN_GRAPHITI_URL=http://localhost:8080` enables real Graphiti runtime adapter.
- `ARN_GRAPHITI_API_KEY=...` sets Graphiti bearer token.
- `ARN_GRAPHITI_GROUP_ID=default` scopes Graphiti operations.
- `ARN_GRAPHITI_HEALTH_ENDPOINT=/health`, `ARN_GRAPHITI_READY_ENDPOINT=/ready`, `ARN_GRAPHITI_EDGES_ENDPOINT=/edges`, and `ARN_GRAPHITI_SEARCH_RELATED_ENDPOINT=/search/related` define exact Graphiti runtime contract endpoints.
- `ARN_GRAPHITI_STRICT_CONTRACT=true` validates Graphiti search contract (`list` or `{ "results": [...] }`) during startup.
- `ARN_MEM0_ENABLED=true` enables real Mem0 adapter.
- `ARN_MEM0_CONFIG_JSON='{"vector_store": ...}'` overrides Mem0 config at runtime.
- `ARN_MEM0_STRICT_STARTUP=true` fails startup if Mem0 real mode is enabled without valid config.
- `ARN_LANGFUSE_ENABLED=true` enables Langfuse tracing.
- `ARN_RERANK_MIN_LEXICAL_SCORE=0.15` sets lexical validation floor for reranking.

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
| Retrieval dense embeddings | sentence-transformers (default real path) and OpenAI providers (`ARN_USE_REAL_EMBEDDINGS=true`) | deterministic local hash embedding | model/API credentials and runtime dependencies |
| Retrieval lexical | LanceDB FTS index/query with normalized lexical query | in-memory BM25 lexical retrieval | Lance FTS capability in local runtime |
| Retrieval fusion/rerank | RRF fusion + normalized cross-encoder rerank + lexical-floor validation | lexical-weighted fallback rerank | cross-encoder model availability |
| Graph plane | `FalkorGraphAdapter` and configurable `GraphitiRuntimeAdapter` runtime contract endpoints (`ARN_GRAPH_BACKEND=graphiti`) | `FallbackGraphAdapter` (in-memory) | reachable Graphiti runtime URL and credentials |
| Memory plane | `Mem0Adapter` (`ARN_MEM0_ENABLED=true`) with JSON/env config loading + strict startup option | `FallbackMemoryAdapter` (in-memory) | Mem0 backend/config and credentials |
| Causal lane | DoWhy + EconML execution paths with richer diagnostics and distribution summaries | statistical fallback estimators with explicit diagnostics | heavy causal dependencies not always installed |
| Observability | Langfuse run + node event coverage across orchestrator + storage/tool interaction traces | no-op via disabled flag | Langfuse host + keys |

## Graphiti runtime contract

When `ARN_GRAPH_BACKEND=graphiti`, runtime behavior is:

1. Startup probe:
   - `GET $ARN_GRAPHITI_HEALTH_ENDPOINT` (default `/health`).
   - If health is non-2xx, `GET $ARN_GRAPHITI_READY_ENDPOINT` (default `/ready`) must be 2xx.
2. Write edge:
   - `POST $ARN_GRAPHITI_EDGES_ENDPOINT` (default `/edges`) with:
     ```json
     {
       "source": "src",
       "relation": "rel",
       "destination": "dst",
       "provenance": "retrieval",
       "group_id": "default"
     }
     ```
3. Related search:
   - `POST $ARN_GRAPHITI_SEARCH_RELATED_ENDPOINT` (default `/search/related`) with:
     ```json
     { "entity": "node-id", "group_id": "default" }
     ```
   - Expected response: either `[{...}]` or `{ "results": [{...}] }`.
4. Optional strict contract probe:
   - With `ARN_GRAPHITI_STRICT_CONTRACT=true`, startup validates search response shape before accepting real mode.

## Local run commands

```bash
# Start API server
make dev

# Seed corpus
make ingest

# Smoke test
make smoke

# Validate fallback integrations
make validate-fallback

# Validate real integrations (expects all real dependencies/endpoints configured)
make validate-real
```

## Test commands

```bash
# Full test suite
make test

# Integration mode coverage
pytest -q tests/unit/test_real_integrations.py tests/e2e/test_integration_modes.py

# Retrieval quality checks
pytest -q tests/unit/test_retrieval_quality.py

# Integration validation script checks
python scripts/validate_integrations.py --expect fallback
python scripts/validate_integrations.py --expect real
```
