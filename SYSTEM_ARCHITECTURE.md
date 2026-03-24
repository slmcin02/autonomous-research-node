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
- BM25/full-text index
- reranked retrieval results
- document metadata

Do not use for:
- session memory
- mutable fact truth
- raw analytics tables

### B. Analytics plane — DuckDB
Purpose:
- experiment tables
- market data
- feature tables
- evaluation results
- numeric scoring
- derived metrics

Do not use for:
- long-form retrieval corpus
- graph relationships as the primary store

### C. Temporal graph plane — Graphiti on FalkorDB/FalkorDBLite
Purpose:
- entities
- relationships
- temporal validity
- learned-at timestamps
- provenance edges
- multi-hop graph queries

Do not use for:
- generic session memory
- bulk numeric analytics

### D. Scoped memory plane — Mem0
Purpose:
- user preferences
- session memory
- project notes
- agent working preferences

Do not use for:
- claim truth
- literature corpus
- graph facts that need bi-temporal tracking

## 3. Agent roles

### Planner
Input: user task, project context, memory summaries
Output: execution plan, sub-questions, routing directives

### Retriever
Input: search intents, sub-queries
Output: evidence packets from LanceDB, Graphiti, Semantic Scholar, OpenAlex
Retrieval pattern:
1. query decomposition
2. hybrid retrieval in LanceDB
3. reranking
4. optional graph expansion
5. evidence packet assembly

### Analyst
Input: evidence packets, tables, signals
Output: synthesis, candidate claims, structured observations, tables

### Critic
Input: analyst output
Output: attack report, weak points, counter-evidence requests, confidence downgrades

### Causal Refuter
Input: candidate claim + causal question + dataset
Output: estimand, estimate, refutation results, robustness summary
Libraries:
- DoWhy
- EconML
- optional causal-learn later

### Formal Verifier
Input: formalizable subclaims, scoring invariants, logical constraints
Output: Lean artifacts, pass/fail proof status, verifier notes
Leanstral may draft; Lean 4 checker decides.

### Executor
Input: bounded approved tasks
Output: tool results, artifacts, logs
Runtime:
- Docker-bounded jobs by default
- Open Interpreter only for explicitly allowed bounded tasks

### Archivist
Input: final run state
Output:
- claim ledger
- evidence package
- run summary
- citations/provenance bundle
- trace links

## 4. Claim lifecycle
1. Proposed
2. Supported
3. Weakly Supported
4. Refuted
5. Formally Verified (formal lane only)
6. Unresolved

Every claim record must include:
- `claim_id`
- statement text
- domain
- source list
- supporting evidence IDs
- opposing evidence IDs
- confidence score
- uncertainty notes
- formalizable flag
- causal status
- archive timestamp

## 5. Retrieval strategy

### Default path
- semantic chunking
- hybrid BM25 + vector search in LanceDB
- RRF or cross-encoder rerank
- graph expansion when entity bridging is needed

### Graph augmentation rule
Use Graphiti query expansion only when:
- the question is multi-hop
- entities bridge domains
- temporal provenance matters

## 6. Model routing

### Baseline local routing
- Qwen3-8B: planner, retriever helper, critic helper, lightweight reasoning

### Benchmark branch
- Qwen3.5-9B: optional replacement candidate after local evals

### Specialized / optional
- Leanstral: proof assistance
- heavier code model via API or future hardware: coding/evolution heavy tasks

## 7. Execution safety
- Docker executor is default
- no secrets mounted unless task explicitly requires them
- readonly mounts whenever possible
- network policy per job
- Open Interpreter only through an allowlisted action schema
- human gate for file mutation outside workspace or any broker/API action

## 8. Observability
Langfuse traces:
- node entry/exit
- model calls
- tool calls
- retrieval results
- claim status transitions
- errors
- latency and token/cost metrics

## 9. Finance lane
V1 supports:
- research
- feature extraction
- backtesting support
- paper-mode decision support
- no autonomous live trading

## 10. Audio lane
V1 supports:
- FFT
- MFCC
- spectral centroid
- ZCR
- comparative pattern analysis
- provenance-backed reports

## 11. Formal lane
V1 supports:
- scoring rules
- invariants
- logic rules
- theorem-like subclaims
- proof drafting assistance
- local Lean validation

## 12. What Codex must not change
- separated planes
- bounded execution default
- Mem0 scope
- Graphiti backend default
- claim lifecycle
- provenance requirement
