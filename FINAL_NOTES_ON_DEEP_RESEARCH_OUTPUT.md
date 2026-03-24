# Final Notes on the Deep-Research Output

The deep-research report was useful, but these parts must be corrected before implementation:

## Correct
- LangGraph as orchestrator
- LanceDB hybrid retrieval with reranking
- DuckDB analytics
- Graphiti temporal graph
- Mem0 scoped memory
- Semantic Scholar + OpenAlex intake
- DoWhy + EconML causal lane
- Lean 4 + Leanstral proof workflow
- OpenEvolve baseline + ShinkaEvolve challenger
- Langfuse observability
- MCP support
- Docker-bounded execution

## Corrected
- Use **FalkorDB/FalkorDBLite**, not Kuzu, as the graph backend default.
- Use **Qwen3-8B** as the baseline worker on GTX 1080 8GB.
- Treat **Qwen3.5-9B** as optional benchmark branch.
- Do not treat Open Interpreter or sandboxes as fully solved security.
- Do not use outdated LangChain graph imports in sample code.
- Do not rely on rough package names from prose; use current package names from the lock/config.

## Not accepted as architecture truth
- any “near-100% certainty” language for empirical domains
- any implied autonomous live-trading execution
- any collapse of the four storage planes into fewer systems
