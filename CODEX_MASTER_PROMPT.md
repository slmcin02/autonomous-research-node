You are implementing the repository `autonomous-research-node` from scratch.

Read these files first and obey them in this order:
1. `docs/SYSTEM_ARCHITECTURE.md`
2. `docs/decisions/*.md`
3. `docs/INTERFACES_AND_SCHEMAS.md`
4. `docs/MEMORY_CONSISTENCY_MODEL.md`
5. `docs/IMPLEMENTATION_PHASES.md`

## Mission
Build a local-first autonomous research node with separated data planes, stateful orchestration, provenance-backed claims, bounded execution, and formal/causal specialty lanes.

## Non-negotiable rules
- Do not collapse LanceDB, DuckDB, Graphiti, and Mem0 into one store.
- Do not make Open Interpreter the orchestrator or unrestricted OS controller.
- Do not change the graph backend default away from FalkorDB/FalkorDBLite unless an ADR explicitly says so.
- Do not mark claims as formally verified unless Lean validation passed.
- Do not remove provenance fields.
- Do not implement autonomous live trading.
- Do not invent new architecture without recording an ADR in `docs/decisions/`.

## Required stack
- Python 3.13
- FastAPI
- LangGraph
- LanceDB
- DuckDB
- Graphiti
- FalkorDB/FalkorDBLite
- Mem0 OSS
- DoWhy
- EconML
- Lean 4 integration hooks
- Langfuse
- MCP integration hooks
- Docker executor

## Coding rules
- Use typed Python.
- Use Pydantic v2 models for state and schemas.
- Keep node code pure where practical.
- Isolate external services behind clients in `services/*`.
- Add tests for every node and every storage client.
- Every run must emit traces.
- Every evidence packet must preserve locator metadata.

## Deliver in order
1. repo scaffold
2. config and settings
3. orchestrator and state models
4. storage clients
5. retrieval pipeline
6. analyst/critic nodes
7. causal lane
8. archive/export
9. formal lane
10. bounded execution lane
11. evolution lane
12. eval harness

## Acceptance criteria
By the end of implementation:
- `make test` passes
- `make dev` boots API and local services
- sample ingestion works
- sample query produces evidence-backed claim ledger
- traces visible in Langfuse
- export bundle generated in `artifacts/`

When uncertain, choose the simplest implementation that preserves the architecture.
