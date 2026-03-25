# System Architecture

## 1. Top-level design

```text
User / API / CLI
      |
      v
LangGraph Orchestrator
  ├─ Planner
  ├─ Retriever
  ├─ Analyst
  ├─ Critic
  ├─ Causal Refuter
  ├─ Formal Verifier
  ├─ Executor
  └─ Archivist
      |
      +--> Observability (Langfuse)
      +--> Tool Layer (MCP)
      +--> Storage Planes
```

## 2. Storage planes

### A. Retrieval plane — LanceDB
Purpose:
- chunked documents
- embeddings
- FTS lexical index
- reranked retrieval results
- document metadata

### B. Analytics plane — DuckDB
Purpose:
- experiment tables
- evaluation results
- numeric scoring
- derived metrics

### C. Temporal graph plane — Graphiti on FalkorDB/FalkorDBLite
Purpose:
- entities
- relationships
- provenance edges
- multi-hop graph queries

### D. Scoped memory plane — Mem0
Purpose:
- user preferences
- session memory
- project notes
- agent working preferences

## 3. Current implementation notes

- Retrieval is implemented as pluggable dense + lexical + fusion + rerank components.
- Graph plane currently uses a real Falkor adapter when Redis endpoint is available, otherwise explicit fallback adapter. Graphiti runtime integration remains a blocker.
- Memory plane uses real Mem0 adapter when enabled, otherwise explicit fallback adapter.
- Causal lane executes DoWhy/EconML when available, otherwise explicit fallback estimators.
- Docker-bounded execution remains the default executor; Open Interpreter remains optional and bounded.
- Qwen3-8B remains the baseline local worker assumption.
- OpenEvolve remains baseline and ShinkaEvolve remains challenger.

## 4. Implementation status matrix

| component | real | fallback | remaining blocker |
|---|---|---|---|
| Retrieval embeddings | sentence-transformers provider | deterministic hash embeddings | model/artifact availability |
| Retrieval lexical | LanceDB FTS | no lexical branch if FTS unavailable | local Lance FTS support |
| Graph plane | FalkorDB adapter via RedisGraph protocol | in-memory fallback adapter | complete Graphiti runtime integration |
| Memory plane | Mem0 adapter | in-memory fallback adapter | Mem0 backend/config |
| Causal lane | DoWhy + EconML estimators | diff-in-means estimators | optional heavy deps |
| Observability | Langfuse trace/event wiring | disabled mode | host + keys |

## 5. What must not change
- separated planes
- bounded execution default
- Mem0 scope
- Graphiti backend default intent
- claim lifecycle
- provenance requirement
