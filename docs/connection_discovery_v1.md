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

## Local staging capability (not a production deployment)

For a **synthetic example only**, run the explicit-interpreter launcher in PowerShell from an approved local staging root:

```powershell
$root = '<approved-staging-root>'
& "$root\tools\Invoke-ConnectionDiscovery.ps1" `
  -InputJson "$root\inputs\example-earth.json" `
  -ProjectId EARTH `
  -AsOfUtc '2026-11-20T20:00:00Z' `
  -PythonExecutable '<path-to-python-3.13-or-newer>'
```

The portable source wrapper is `tools/Invoke-ConnectionDiscovery.ps1`; the synthetic sample is `benchmarks/golden/connection_discovery_example.json`. The script reads **only a regular file immediately within the approved local `inputs` directory**, rejects symlinks, and does not write results, create tasks, send data over the network, or access protected external workloads. A caller must separately enforce project authorization: `--allow-project` is a scope declaration, not authentication.

The accompanying Python `services.orchestrator.connection_discovery_runner` accepts only strict JSON on standard input (max 512 KiB), rejects duplicate keys, unknown fields, invalid types, oversized budgets, and foreign project data; it emits a deterministic SHA-256 input receipt and *provisional* connection/experiment proposals. No model or truth probability is promoted.

Local isolated qualification covered Python 3.13, 3.14, and early 3.15 release candidates. Production integration, historical-source provenance, effective user authorization, durable audit receipts, continuous source ingestion, full repository CI and rollback/cold-boot acceptance are not yet certified.

## Legacy retrieval compatibility adapter

`services/orchestrator/connection_source_adapter.py` provides a **pure, read-only, fail-closed projection** of the current Research Node `evidence_package` shape. Historical retrieval packets lack independent original-publication lineage and claim-level review receipts; they are quarantined by default.

The adapter requires a separately trusted `ReviewReceipt` matching each evidence ID, original source ID, project, source span, primary origin, family, publication/capture/review timestamps, and independently adjudicated stance. The trusted receipt-ID set must come from the existing authorized review/approval registry, **not** the untrusted retrieval packet itself. It does not authenticate that registry; its caller must do so.

A low-ranked retrieved article, an irrelevant passage, or a snippet containing negation cannot independently create positive or negative claim evidence. Tests specifically preserve `MENTION` despite retrieval score `0.01` and the word “No”. No graph edges are inferred from the existing run-to-evidence `supported_by` trace.

**Installation is not yet production integration.** The adapter does not load canonical review receipts from the live Rabbit/Research Node stores, schedule source collection, persist findings, or modify the existing adjudication pipeline. These remain separate work and acceptance gates.
