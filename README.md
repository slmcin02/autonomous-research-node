# autonomous-research-node

Local-first autonomous research node with separated planes:
- Retrieval plane (LanceDB)
- Analytics plane (DuckDB)
- Graph plane (Falkor adapter + Graphiti runtime HTTP adapter)
- Scoped memory plane (Mem0 adapter)

## Quickstart

```bash
make install
make ingest
make smoke
make dev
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

- `ARN_USE_REAL_EMBEDDINGS=true` enables real embedding providers (default `true`; fallback auto-applies if unavailable).
- `ARN_EMBED_PROVIDER=sentence_transformers|openai` chooses embedding backend.
- `ARN_EMBED_MODEL=sentence-transformers/all-mpnet-base-v2` selects sentence-transformers model.
- `ARN_OPENAI_EMBED_MODEL=text-embedding-3-large` selects OpenAI embedding model.
- `ARN_FALLBACK_EMBED_DIM=64` sets deterministic fallback embedding dimension.
- `ARN_USE_REAL_RERANK=true` enables cross-encoder reranker.
- `ARN_RERANK_MODEL=cross-encoder/ms-marco-MiniLM-L-12-v2` sets reranker model.
- `ARN_RERANK_MIN_LEXICAL_SCORE=0.15` sets lexical validation floor.
- `ARN_GRAPH_BACKEND=auto|falkor|graphiti` chooses graph backend preference order.
- `ARN_GRAPH_PATH=redis://...` enables real FalkorDB graph adapter.
- `ARN_GRAPHITI_URL=http://localhost:8080` enables Graphiti runtime adapter.
- `ARN_GRAPHITI_API_KEY=...` sets Graphiti bearer token.
- `ARN_GRAPHITI_GROUP_ID=default` scopes Graphiti operations.
- `ARN_GRAPHITI_HEALTH_ENDPOINT=/health`, `ARN_GRAPHITI_READY_ENDPOINT=/ready`, `ARN_GRAPHITI_EDGES_ENDPOINT=/edges`, `ARN_GRAPHITI_SEARCH_RELATED_ENDPOINT=/search/related` define Graphiti contract endpoints.
- `ARN_GRAPHITI_STRICT_CONTRACT=true` validates Graphiti search contract (`list` or `{ "results": [...] }`) during startup.
- `ARN_MEM0_ENABLED=true` enables real Mem0 adapter.
- `ARN_MEM0_CONFIG_JSON='{"vector_store": ...}'` overrides Mem0 config at runtime.
- `ARN_MEM0_PROJECT=autonomous-research-node` sets Mem0 project namespace.
- `ARN_MEM0_USER_ID=default` sets Mem0 scope.
- `ARN_MEM0_STRICT_STARTUP=true` fails startup if Mem0 real mode is enabled without valid config.
- `ARN_LANGFUSE_ENABLED=true` enables Langfuse tracing.

## Exact runbook commands

```bash
# install
make install

# fallback mode
make run-fallback

# real mode (expects real dependencies/endpoints/credentials)
make run-real

# tests
make test

# validation
make validate
make validate-fallback
make validate-real

# CI parity checks
make ci
```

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
