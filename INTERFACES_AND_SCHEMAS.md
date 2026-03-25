# Interfaces and Schemas

## 1. Core orchestrator state

```python
from typing import Any, Literal
from pydantic import BaseModel

class ClaimRef(BaseModel):
    claim_id: str
    text: str
    status: Literal[
        "proposed",
        "supported",
        "weakly_supported",
        "refuted",
        "formally_verified",
        "unresolved",
    ]
    confidence: float
    evidence_ids: list[str] = []
    opposing_evidence_ids: list[str] = []

class RunState(BaseModel):
    run_id: str
    user_query: str
    project_id: str | None = None
    subqueries: list[str] = []
    evidence_packet_ids: list[str] = []
    candidate_claims: list[ClaimRef] = []
    planner_notes: str | None = None
    analyst_notes: str | None = None
    critic_notes: str | None = None
    causal_notes: str | None = None
    formal_notes: str | None = None
    execution_notes: str | None = None
    archive_id: str | None = None
    next_action: str | None = None
    human_review_required: bool = False
    errors: list[str] = []
```

## 2. Evidence packet

```json
{
  "evidence_id": "ev_...",
  "source_type": "paper|note|table|audio|web|graph",
  "source_id": "...",
  "title": "...",
  "locator": {
    "url": "...",
    "doc_id": "...",
    "chunk_id": "...",
    "page": 12,
    "line_range": "120-140"
  },
  "text": "...",
  "score": 0.87,
  "retrieval_mode": "hybrid|graph|graph_augmented|citation_expand",
  "timestamp_ingested": "ISO-8601",
  "metadata": {
    "authors": ["..."],
    "year": 2026,
    "doi": "...",
    "domain": "physics"
  }
}
```

## 3. Claim record schema

```json
{
  "claim_id": "cl_...",
  "statement": "...",
  "domain": "finance|audio|physics|general",
  "status": "supported",
  "confidence": 0.71,
  "uncertainty_notes": "...",
  "formalizable": false,
  "causal_status": "not_applicable|pending|estimated|refuted",
  "evidence_for": ["ev_1", "ev_2"],
  "evidence_against": ["ev_3"],
  "created_at": "ISO-8601",
  "updated_at": "ISO-8601"
}
```

## 4. API surface

### POST `/runs`
Create a run.

Request:
```json
{ "query": "...", "project_id": "optional" }
```

Response:
```json
{ "run_id": "run_...", "status": "started" }
```

### GET `/runs/{run_id}`
Return current state, node progress, and claim ledger.

### POST `/ingest/documents`
Ingest docs/notes/papers.

### POST `/ingest/audio`
Ingest audio for feature extraction.

### GET `/claims/{claim_id}`
Return claim, evidence, and trace summary.

### POST `/tools/execute`
Bounded execution endpoint. Must pass allowlist policy.

## 5. Retrieval contract
Retriever returns:
- top evidence packets
- retrieval diagnostics
- which retrieval modes were used
- optional graph expansion notes
- rerank diagnostics with lexical validation floor (`ARN_RERANK_MIN_LEXICAL_SCORE`)

## 5a. Graphiti runtime contract

Startup contract:
- `GET /health` (or `ARN_GRAPHITI_HEALTH_ENDPOINT`)
- fallback readiness probe `GET /ready` (or `ARN_GRAPHITI_READY_ENDPOINT`)
- optional strict probe with `ARN_GRAPHITI_STRICT_CONTRACT=true`:
  - `POST /search/related` (or configured endpoint)
  - request body: `{ "entity": "__contract_probe__", "group_id": "<group>" }`
  - valid responses: `list[object]` or `{ "results": list[object] }`

Write contract:
- `POST /edges` (or `ARN_GRAPHITI_EDGES_ENDPOINT`)
- body:
  - `source: str`
  - `relation: str`
  - `destination: str`
  - `provenance: str`
  - `group_id: str`

Search contract:
- `POST /search/related` (or `ARN_GRAPHITI_SEARCH_RELATED_ENDPOINT`)
- body:
  - `entity: str`
  - `group_id: str`

## 6. Formal verification contract
Input:
- formal statement
- assumptions
- optional draft proof

Output:
- verified: bool
- lean_file_path
- errors
- proof_summary

## 7. Causal contract
Input:
- dataset locator
- treatment
- outcome
- covariates
- graph (optional)
- estimand request

Output:
- identified_estimand
- estimate
- estimator_name
- confidence_interval
- refutation_results
- diagnostics
- notes
