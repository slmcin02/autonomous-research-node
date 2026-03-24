# Autonomous Research Node — Codex Implementation Pack

This pack is the **final build spec** synthesized from the full thread.

## Objective
Build a **local-first autonomous research node** that can:
- ingest papers, notes, structured data, and audio
- retrieve grounded evidence with hybrid search
- maintain separate data planes for retrieval, analytics, temporal facts, and scoped memory
- run a stateful multi-agent graph for planning, retrieval, analysis, critique, causal refutation, formal verification, bounded execution, and archiving
- preserve provenance for every claim
- support finance research, audio/harmonics research, and general scientific discovery workflows
- remain compatible with the user's current baseline laptop build philosophy and later scale to larger hardware

## Locked stack
- **Orchestrator:** LangGraph
- **Retrieval:** LanceDB with hybrid BM25 + vector search and reranking
- **Temporal graph / provenance:** Graphiti on **FalkorDB/FalkorDBLite**
- **Analytics:** DuckDB
- **Scoped memory:** Mem0 OSS
- **Literature intake:** Semantic Scholar API + OpenAlex
- **Causal lane:** DoWhy + EconML
- **Formal lane:** Lean 4 locally; Leanstral optional assistant
- **Evolution lane:** OpenEvolve baseline; ShinkaEvolve challenger; CodeEvolve/DeepEvolve experimental
- **Local worker model:** Qwen3-8B baseline; Qwen3.5-9B benchmark branch
- **Observability:** Langfuse self-hosted
- **Tool standardization:** MCP
- **Optimization layer:** DSPy later phase only
- **Execution:** Docker-bounded execution as default; Open Interpreter as bounded tool only

## Non-goals
- No universal truth machine claims
- No unrestricted OS-control-first architecture
- No collapsing all memory/data into one store
- No automatic broker execution in v1
- No graph DB as the default store for everything

## Hard architectural rules
1. **Separated planes stay separated**.
2. **Every claim must have provenance**.
3. **All high-impact actions are bounded and reviewable**.
4. **Formal proof is for formalizable claims only**.
5. **Empirical claims require scoring, refutation, and uncertainty**.
6. **Open Interpreter never becomes the system brain**.
7. **Graphiti default backend is FalkorDB/FalkorDBLite, not Kuzu**.
8. **Codex must implement this exact architecture unless a file in `/docs/decisions/` explicitly overrides it**.

## Deliverables in this pack
- `SYSTEM_ARCHITECTURE.md` — canonical build spec
- `REPO_STRUCTURE.md` — exact repo layout
- `INTERFACES_AND_SCHEMAS.md` — contracts, schemas, and storage rules
- `MEMORY_CONSISTENCY_MODEL.md` — explicit read/write/conflict rules across planes
- `IMPLEMENTATION_PHASES.md` — phased build order and acceptance criteria
- `CODEX_MASTER_PROMPT.md` — the prompt to hand Codex
- `.env.example` — required configuration surface
- `docker-compose.yml` — service scaffold
- `tasks_codex.json` — machine-readable backlog

## Immediate build order
1. Spine: LangGraph app, config, service boot, basic traces
2. Storage: LanceDB + DuckDB + FalkorDB/Graphiti + Mem0
3. Retrieval: hybrid + rerank + provenance packages
4. Agent graph: planner → retriever → analyst → critic → causal refuter → verifier → archivist
5. Tooling: Semantic Scholar, OpenAlex, MCP, Docker executor
6. Specialty lanes: Lean 4, OpenEvolve, audio lane
7. Eval/observability hardening

## Definition of done for v1
A developer can run one command, bring up the node, ingest a seed corpus, ask a grounded research question, see traces, inspect cited evidence, view claim status, and export an archive package.
