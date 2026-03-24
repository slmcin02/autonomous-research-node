# Repository Structure

```text
autonomous-research-node/
├─ pyproject.toml
├─ README.md
├─ .env.example
├─ docker-compose.yml
├─ Makefile
├─ docs/
│  ├─ SYSTEM_ARCHITECTURE.md
│  ├─ decisions/
│  │  ├─ 0001-separated-data-planes.md
│  │  ├─ 0002-graphiti-falkordb-default.md
│  │  ├─ 0003-open-interpreter-bounded-only.md
│  │  └─ 0004-formal-lane-lean-only-source-of-truth.md
│  ├─ prompts/
│  │  ├─ planner.md
│  │  ├─ analyst.md
│  │  ├─ critic.md
│  │  ├─ archivist.md
│  │  └─ verifier.md
│  └─ api/
│     └─ openapi.yaml
├─ conf/
│  ├─ settings.yaml
│  ├─ model_routing.yaml
│  ├─ retrieval.yaml
│  ├─ memory.yaml
│  ├─ observability.yaml
│  └─ safety.yaml
├─ data/
│  ├─ lancedb/
│  ├─ duckdb/
│  ├─ graphiti/
│  ├─ mem0/
│  ├─ ingest/
│  ├─ exports/
│  └─ tmp/
├─ scripts/
│  ├─ bootstrap_dev.sh
│  ├─ bootstrap_windows.ps1
│  ├─ ingest_seed_corpus.py
│  ├─ smoke_test.py
│  └─ export_claim_ledger.py
├─ services/
│  ├─ api/
│  │  ├─ main.py
│  │  ├─ deps.py
│  │  └─ routes/
│  ├─ orchestrator/
│  │  ├─ graph.py
│  │  ├─ state.py
│  │  ├─ nodes/
│  │  │  ├─ planner.py
│  │  │  ├─ retriever.py
│  │  │  ├─ analyst.py
│  │  │  ├─ critic.py
│  │  │  ├─ causal_refuter.py
│  │  │  ├─ formal_verifier.py
│  │  │  ├─ executor.py
│  │  │  └─ archivist.py
│  │  └─ policies/
│  │     ├─ routing.py
│  │     ├─ human_gate.py
│  │     └─ confidence.py
│  ├─ retrieval/
│  │  ├─ lancedb_store.py
│  │  ├─ chunking.py
│  │  ├─ rerank.py
│  │  ├─ graph_query.py
│  │  └─ query_decomposition.py
│  ├─ storage/
│  │  ├─ duck.py
│  │  ├─ graphiti_client.py
│  │  ├─ falkordb_client.py
│  │  ├─ mem0_client.py
│  │  └─ provenance.py
│  ├─ intake/
│  │  ├─ semanticscholar.py
│  │  ├─ openalex.py
│  │  ├─ mcp_server.py
│  │  └─ normalize.py
│  ├─ causal/
│  │  ├─ dowhy_runner.py
│  │  ├─ econml_runner.py
│  │  └─ schemas.py
│  ├─ formal/
│  │  ├─ lean_runner.py
│  │  ├─ leanstral_client.py
│  │  └─ proof_schema.py
│  ├─ evolve/
│  │  ├─ openevolve_runner.py
│  │  ├─ shinkaevolve_runner.py
│  │  └─ benchmark_harness.py
│  ├─ exec/
│  │  ├─ docker_runner.py
│  │  ├─ oi_bridge.py
│  │  └─ action_schema.py
│  ├─ memory/
│  │  ├─ consistency.py
│  │  ├─ summarizer.py
│  │  └─ recall.py
│  ├─ observability/
│  │  ├─ langfuse_client.py
│  │  └─ tracing.py
│  └─ eval/
│     ├─ retrieval_eval.py
│     ├─ claim_eval.py
│     ├─ causal_eval.py
│     ├─ proof_eval.py
│     └─ pipeline_eval.py
├─ tests/
│  ├─ unit/
│  ├─ integration/
│  └─ e2e/
└─ artifacts/
   ├─ claims/
   ├─ reports/
   └─ traces/
```
