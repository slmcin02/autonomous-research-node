# autonomous-research-node

Local-first autonomous research node with separated planes:
- Retrieval plane (LanceDB)
- Analytics plane (DuckDB)
- Graph plane (FalkorDB adapter; Graphiti runtime pending)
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
# Retrieval (LanceDB + sentence-transformers)
python -m pip install -e .[retrieval]

# Graph (FalkorDB/RedisGraph client)
python -m pip install -e .[graph]

# Memory (Mem0)
python -m pip install -e .[memory]

# Causal (DoWhy + EconML)
python -m pip install -e .[causal]

# Observability (Langfuse)
python -m pip install -e .[observability]
```

## Runtime flags

- `ARN_USE_REAL_EMBEDDINGS=true` enables sentence-transformer embeddings for retrieval.
- `ARN_GRAPH_PATH=redis://...` enables real FalkorDB graph adapter.
- `ARN_MEM0_ENABLED=true` enables real Mem0 adapter.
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
| Retrieval dense embeddings | sentence-transformers provider (`ARN_USE_REAL_EMBEDDINGS=true`) | deterministic local hash embedding | model download/runtime dependencies |
| Retrieval lexical | LanceDB FTS index/query | none (if FTS unavailable returns empty lexical branch) | Lance FTS capability in local runtime |
| Retrieval fusion/rerank | RRF fusion + cross-encoder rerank | lexical rerank fallback when cross-encoder unavailable | cross-encoder model availability |
| Graph plane | `FalkorGraphAdapter` over FalkorDB/RedisGraph protocol | `FallbackGraphAdapter` (in-memory) | full Graphiti runtime integration is still pending |
| Memory plane | `Mem0Adapter` (`ARN_MEM0_ENABLED=true`) | `FallbackMemoryAdapter` (in-memory) | Mem0 backend/config and credentials |
| Causal lane | DoWhy + EconML execution paths | statistical fallback estimators | heavy causal dependencies not always installed |
| Observability | Langfuse client traces/events | no-op via disabled flag | Langfuse host + keys |

