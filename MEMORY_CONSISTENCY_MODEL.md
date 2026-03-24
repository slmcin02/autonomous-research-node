# Memory Consistency Model

This is the missing discipline layer Codex must implement.

## 1. Source-of-truth rules
- **LanceDB** = retrieval corpus truth for document chunks and retrieval metadata
- **DuckDB** = truth for numeric/analytic tables and evaluations
- **Graphiti/FalkorDB** = truth for temporal entity relationships and provenance edges
- **Mem0** = truth for scoped session/user/project memory only

No plane may silently overwrite another plane’s truth objects.

## 2. Write rules
### Planner
- may write run-local planning notes only
- may request memory recall but not persist facts directly

### Retriever
- may write retrieval diagnostics
- may not mark claims true

### Analyst
- may create candidate claims
- may not set `formally_verified`

### Critic
- may downgrade confidence or request counter-evidence
- may not delete claims

### Causal Refuter
- may update `causal_status`
- must store estimator and refutation artifacts in DuckDB + archive metadata

### Formal Verifier
- only lane allowed to set `formally_verified`
- must attach Lean output and checker results

### Executor
- may create tool artifacts
- may not update claim truth directly

### Archivist
- may freeze run outputs into final export bundles
- may not mutate prior raw evidence objects

## 3. Conflict resolution
If planes disagree:
1. Preserve both records
2. Create a conflict record
3. Lower claim confidence
4. Route to Critic and optionally Causal/Formal lanes
5. Never erase contradictory evidence

## 4. Session memory policy
Mem0 stores:
- user preferences
- project aliases
- recent workflow state
- reusable notes approved for memory

Mem0 does not store:
- raw paper claims as truth
- unresolved contradictions as settled facts
- large corpora

## 5. Temporal precedence
Graphiti records both:
- when fact was true in the world
- when the system learned it

Queries must support:
- current best-known view
- prior belief state as-of timestamp

## 6. Human gate policy
Required for:
- deletion outside workspace
- broker/api actions
- credential changes
- OS mutations outside allowed sandbox
- promoting claim status to externally published report when confidence < threshold
