# Implementation Phases

## Phase 1 — Spine
Goal: runnable core service with traces and state graph

Tasks:
- FastAPI service
- LangGraph state graph
- config loader
- Langfuse integration
- health endpoints
- run lifecycle endpoints

Acceptance:
- `make dev` starts API + traces
- `POST /runs` creates a run and advances through stub nodes

## Phase 2 — Storage and retrieval
Goal: evidence-backed retrieval and separated planes

Tasks:
- LanceDB store
- semantic chunking
- BM25/full-text + vector hybrid retrieval
- reranking
- DuckDB analytics database
- Mem0 scoped memory integration
- Graphiti + FalkorDB/FalkorDBLite integration
- provenance object model

Acceptance:
- ingest docs
- retrieve hybrid results
- archive evidence packets with provenance

## Phase 3 — Research lanes
Goal: analysis, critique, causal, and archive loop

Tasks:
- analyst node
- critic node
- DoWhy + EconML lane
- OpenAlex + Semantic Scholar intake
- claim ledger
- archive/export pipeline
- graph-augmented retrieval path

Acceptance:
- question produces claims + evidence + critique + causal report where applicable

## Phase 4 — Formal and execution lanes
Goal: bounded execution and formal validation

Tasks:
- Lean 4 runner
- Leanstral client (optional)
- Docker executor
- Open Interpreter bounded bridge
- human approval policy

Acceptance:
- formalizable test claim can be checked
- bounded tool action creates auditable artifact

## Phase 5 — Evolution and optimization
Goal: research-grade improvement loops

Tasks:
- OpenEvolve baseline
- ShinkaEvolve challenger
- DSPy for Retriever/Critic optimization
- benchmark harness
- advanced eval suites

Acceptance:
- benchmark jobs run and compare evolution engines
- retriever eval score improves after DSPy optimization
