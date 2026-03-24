# autonomous-research-node

Local-first autonomous research node implementing the architecture in this repository:

- Separated planes: retrieval (Lance-style store), analytics (DuckDB), temporal graph (Graphiti/Falkor-style), scoped memory (Mem0-style).
- Orchestrator pipeline: planner → retriever → analyst → critic → causal_refuter → formal_verifier → executor → archivist.
- Provenance-backed claim ledger export.

## Quickstart

```bash
python -m pip install -e .[dev]
python scripts/ingest_seed_corpus.py
python scripts/smoke_test.py
uvicorn services.api.main:app --reload
```

## API

- `POST /ingest/documents`
- `POST /runs`
- `GET /runs/{run_id}`
- `GET /claims/{claim_id}`
- `POST /tools/execute`

## Local end-to-end demo

```bash
make ingest
make smoke
```

This performs sample ingest and a full run that generates and archives claims.
