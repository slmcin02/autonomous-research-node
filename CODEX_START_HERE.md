# Codex Start Here

This folder is the **exact handoff** to give Codex so it can build the Autonomous Research Node fast without drifting off architecture.

## What to upload to Codex
Upload this entire folder or zip.

## What Codex should read first
1. `CODEX_START_HERE.md`
2. `CODEX_MASTER_PROMPT.md`
3. `docs/SYSTEM_ARCHITECTURE.md`
4. `docs/INTERFACES_AND_SCHEMAS.md`
5. `docs/MEMORY_CONSISTENCY_MODEL.md`
6. `docs/IMPLEMENTATION_PHASES.md`
7. `tasks_codex.json`
8. `docker-compose.yml`
9. `.env.example`

## Critical corrections from the deep-research output
These are locked. Codex must use these corrections, not the rough draft snippets from the research report.

- Use **`langgraph`**, not `langchain.graph`, for orchestration imports.
- Use **Graphiti on FalkorDB/FalkorDBLite** as the temporal graph default.
- Pin **`graphiti-core>=0.28.2`**.
- Use **`openevolve`** as the baseline evolution package.
- Use **Qwen3-8B** as the GTX 1080 8GB baseline local worker.
- Treat **Qwen3.5-9B** as a benchmark branch, not the default.
- Keep **Open Interpreter** bounded and optional.
- Keep **Docker-bounded execution** as the default executor.
- Keep **LanceDB hybrid BM25 + vector + rerank** as the retrieval baseline.
- Keep **DoWhy + EconML** together in the causal lane.
- Keep **Langfuse** for observability from day one.

## Repo target
Codex should create a fresh repo named:

`autonomous-research-node`

## Immediate build order
1. repo scaffold and settings
2. storage clients
3. LangGraph orchestrator and state models
4. retrieval pipeline
5. graph and memory layers
6. analyst / critic / archivist
7. causal lane
8. formal lane
9. bounded executor
10. evolution lane
11. API / CLI surface
12. tests, evals, traces

## Success criteria
- `make dev` boots local services and API
- `make test` passes
- sample ingest works
- sample query runs end-to-end
- claim ledger and evidence bundle are emitted
- Langfuse traces are visible
- no architecture drift from separated data planes

## One message to paste into Codex first
Open `PROMPT_TO_PASTE_IN_CODEX.txt` and paste it as the first message.
