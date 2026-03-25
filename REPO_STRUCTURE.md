# Repository Structure

```text
autonomous-research-node/
├─ .github/workflows/ci.yml
├─ pyproject.toml
├─ README.md
├─ AGENTS.md
├─ .env.example
├─ docker-compose.yml
├─ Makefile
├─ services/
│  ├─ api/
│  ├─ orchestrator/
│  ├─ retrieval/
│  ├─ storage/
│  ├─ intake/
│  ├─ causal/
│  ├─ formal/
│  ├─ evolve/
│  ├─ exec/
│  ├─ memory/
│  ├─ observability/
│  └─ eval/
├─ scripts/
│  ├─ bootstrap_dev.sh
│  ├─ bootstrap_windows.ps1
│  ├─ ingest_seed_corpus.py
│  ├─ smoke_test.py
│  └─ validate_integrations.py
├─ tests/
│  ├─ unit/
│  ├─ integration/
│  └─ e2e/
├─ data/
│  ├─ lancedb/
│  ├─ duckdb/
│  ├─ graphiti/
│  ├─ mem0/
│  ├─ ingest/
│  ├─ exports/
│  └─ tmp/
└─ artifacts/
   ├─ claims/
   ├─ reports/
   └─ traces/
```

## Notes
- This repository intentionally keeps separated data/storage planes: retrieval, analytics, graph, and memory.
- The CI workflow validates install, tests, and fallback integration wiring.
