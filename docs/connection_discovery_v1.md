# Stephen OS — Connection & Discovery research kernel (candidate v1)

## Scope

Pure, side-effect-free source/evidence analysis for the existing `autonomous-research-node` orchestration layer. **Not an autonomous production process.** No network requests, filesystem writer, action queue, model promotion, trading, NFL access, scheduling or privileged execution.

The source record must have independent provenance (`primary_source_id`, `source_family_id`), as-of publication and capture timestamps, an exact source span, approved scope, and a separately supplied human/independent stance judgment. Missing provenance is **not corroboration**. Contradiction is never inferred from retrieval rank, low scores, lexical negation, or lack of overlap.

Candidate edges are derived, two-hop, typed, noncausal, and limited to approved sources. Plans are proposals with falsification controls. The self-improvement decision can only reject or mark a candidate for separate independent review; it never deploys.

## Test

From the package root on Python 3.13+ with pytest:

```
python -m pytest -q tests/unit/test_connection_discovery_v1.py
```

## Production integration gates

1. Add the module to an isolated branch of `slmcin02/autonomous-research-node`, evaluate against existing artifacts and contracts, and run all CI.
2. Normalize canonical source provenance using its existing registry and access controls. Never create another authoritative writer or shadow action queue.
3. Integrate carefully into adjudication and graph projections behind explicit flags and compare baseline against challenger on private *approved* test fixtures. Do not upgrade certainty heuristics into probabilities.
4. Qualify persistence/retraction propagation, checkpointing, multi-language entity resolution and source citation, then reviewed release with rollback. This candidate does not implement real autonomous execution or full self-improvement.
5. Keep protected NFL and live Laptop Master workloads unchanged until separate authorization and independent acceptance.
