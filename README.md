# autonomous-research-node

Local-first autonomous research node with separated planes:
- Retrieval plane (LanceDB + lexical/rerank fallback)
- Analytics plane (DuckDB)
- Graph plane (Falkor adapter + Graphiti runtime HTTP adapter + explicit fallback)
- Memory plane (Mem0 adapter + explicit fallback)
- Causal plane (DoWhy/EconML + fallback estimators)
- Observability plane (Langfuse + explicit noop fallback)

Baseline assumptions remain:
- **GPU baseline:** GTX 1080 8GB
- **Local worker baseline:** Qwen3-8B
- **Tool execution default:** Docker-bounded executor
- **Open Interpreter:** optional and bounded
- **Python baseline:** 3.13 (3.13.x is the primary supported runtime)

## Python version policy (wave update)

- **Primary supported version:** Python **3.13**
- **Project metadata:** `requires-python = ">=3.13"`
- **CI default lanes:** Python **3.13**
- **Python 3.14 lane:** non-blocking **audit/experimental** lane in CI (`python314-audit` job)
- **Python 3.11:** no longer a supported baseline in this wave
- **Python 3.14 status:** audit-only until lint + full tests + fallback validation and dependency classification report all pass without blockers/uncertainties.
- **Contributor recommendation:** develop and validate on Python **3.13.x**; treat Python **3.14** results as promotion-readiness telemetry only.

## Quickstart

```bash
python --version  # should report 3.13.x
python -m pip install -e .[dev]
make ingest
make validate-any
make smoke
make dev
```

## Start here (operator UX)

```bash
# 1) Snapshot current operator state
make start-here

# 2) Elite environment preflight + exact remediation commands
make elite-check

# 3) Strongest honest local runtime verification for remaining partial lanes
make validate-real-runtime

# 4) Continue research with explicit confidence tiers
RUN_ID=<run_id> make confidence-status

# 5) Inspect release/readiness for this run
RUN_ID=<run_id> make release-status
```

Answering key operator questions quickly:
- **How do I start?** `make start-here`
- **Is the repo healthy right now?** `make elite-check`
- **Is free-first configured?** `make inspect-cost-governance`
- **Is core free-mode runtime-proven?** `make validate-real-runtime` (or `make validate-free-mode-runtime`)
- **What is still partial and what exact command fixes it?** `make elite-check` (reads `partial_lane_details` with `next_action` + `remediation_command`)
- **What is proven vs strongly supported?** `RUN_ID=<run_id> make confidence-status`
- **What should I run next?** Read each command's `next_action` field.

### Partial lane remediation cheat sheet (free-first defaults)

- Lean 4 formal verifier: `curl https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh -sSf | sh`
- Qwen3-8B baseline worker: `curl -fsSL https://ollama.com/install.sh | sh && ollama pull qwen3:8b`
- MCP tool interface layer (advanced interoperability lane, local CLI surface): `python -m pip install mcp`
- Docker/Open Interpreter bounded execution: `curl -fsSL https://get.docker.com | sh && docker info`

Notes:
- These are local/runtime checks only; no hidden cloud dependency is introduced.
- Optional paid paths remain disabled by default: Leanstral, Qwen3.5-9B, managed Langfuse SaaS.
- MCP is preserved and continuously audited (`mcp_capability_manifest`, `mcp_tool_health_report`), but it is **non-blocking for core research readiness** until full protocol-runtime proof is available.

## Operational runbook (bootstrap wave)

### Boot fallback mode (local-first, no external runtime required)

```bash
python --version  # should report 3.13.x
python -m pip install -e .[dev]
make boot-fallback
make diagnostics-fallback
make inspect-fallback
make smoke-fallback
```

### Boot mixed mode (fallback + selected real services)

```bash
python --version  # should report 3.13.x
python -m pip install -e .[dev,retrieval,graph]
make boot-mixed
make diagnostics-mixed
make inspect-mixed
make smoke-mixed
```

### Boot real mode (all enabled, external-backed where configured)

```bash
python --version  # should report 3.13.x
python -m pip install -e .[dev,retrieval,graph,memory,causal,observability]
make boot-real
make diagnostics-real
make inspect-real
make smoke-real
```

### Stop runtime stack

```bash
make down-stack
```

## Docker compose profiles and startup order

`docker-compose.yml` now exposes profile-oriented startup paths:
- `fallback`: API only with `env/fallback.env`
- `mixed`: API + Redis with `env/mixed.env`
- `real`: API + Redis + Postgres + ClickHouse + Langfuse Web/Worker with `env/real.env`

Startup dependencies are explicit via `depends_on` + health checks for Redis/Postgres/ClickHouse. This keeps local-first fallback fast while enabling richer mixed/real orchestration.

### Graphiti runtime contract support

If Graphiti cannot be containerized in-repo for your environment, use an external Graphiti-compatible runtime and set:
- `ARN_GRAPH_BACKEND=graphiti`
- `ARN_GRAPHITI_URL=https://<your-graphiti-runtime>`
- endpoint overrides as needed:
  - `ARN_GRAPHITI_HEALTH_ENDPOINT`
  - `ARN_GRAPHITI_READY_ENDPOINT`
  - `ARN_GRAPHITI_EDGES_ENDPOINT`
  - `ARN_GRAPHITI_SEARCH_RELATED_ENDPOINT`

Contract checks are enforced via `scripts/validate_integrations.py` and can be made strict with `ARN_GRAPHITI_STRICT_CONTRACT=true`.


## End-to-end research cycle (phase 2C evidence adjudication wave)

Run a complete local-first fallback research cycle with hypothesis-driven revision reasoning
(intake -> multi-hypothesis planning -> per-hypothesis retrieval + scoring -> first-pass synthesis -> first-pass critique -> revision/rescoring -> claim-level evidence adjudication + epistemic scoring -> revised selector -> archive):

```bash
make research-fallback
# or explicit target for hypothesis-driven fallback runs
make research-hypothesis-fallback
# or explicit target for revision-enabled fallback runs
make research-revision-fallback
# explicit adaptive evidence-gap closure + challenger retrieval wave
make research-adaptive-fallback
```

Direct command form:

```bash
python scripts/run_research_cycle.py --query "What is the causal impact of treatment on outcomes?" --project-id fallback-wave
# bootstrapped from prior runs (bounded + explicit)
python scripts/run_research_cycle.py --query "What is the causal impact of treatment on outcomes?" --project-id fallback-wave --bootstrap-prior-run-ids <run_id_a>,<run_id_b> --bootstrap-limit 2
```

Inspect a completed run:

```bash
RUN_ID=<run_id> make inspect-research
# or
python scripts/inspect_research_run.py --run-id <run_id> --artifacts-dir artifacts
```

Validate run artifact schemas:

```bash
RUN_ID=<run_id> make validate-run-artifacts
# epistemic challenge/evaluation bundle validation
BUNDLE=<path_to_epistemic_eval_bundle.json> make validate-epistemic-artifacts
# or
python scripts/validate_run_artifacts.py --run-id <run_id> --artifacts-dir artifacts
# adaptive artifact-only validation
python scripts/validate_adaptive_reasoning_artifacts.py --run-id <run_id> --artifacts-dir artifacts
```

Inspect ranked hypotheses:

```bash
RUN_ID=<run_id> make inspect-ranked-hypotheses
# or
python scripts/inspect_ranked_hypotheses.py --run-id <run_id> --artifacts-dir artifacts
```

Inspect revision outputs:

```bash
RUN_ID=<run_id> make inspect-revision-outputs
# or
python scripts/inspect_revision_outputs.py --run-id <run_id> --artifacts-dir artifacts
```


Inspect adjudicated claim ledgers:

```bash
RUN_ID=<run_id> make inspect-claim-ledger
# or
python scripts/inspect_claim_ledger.py --run-id <run_id> --artifacts-dir artifacts
```

Inspect adaptive evidence gaps and readjudication deltas:

```bash
RUN_ID=<run_id> make inspect-evidence-gaps
RUN_ID=<run_id> make inspect-readjudication-deltas
# or
python scripts/inspect_evidence_gaps.py --run-id <run_id> --artifacts-dir artifacts
python scripts/inspect_readjudication_deltas.py --run-id <run_id> --artifacts-dir artifacts
```


Inspect cross-run reuse/carryover outputs:

```bash
RUN_ID=<run_id> make inspect-cross-run-memory
# or
python scripts/inspect_cross_run_memory.py --run-id <run_id> --artifacts-dir artifacts
```

Generate/rebuild a cross-run memory snapshot from an existing run:

```bash
RUN_ID=<run_id> make generate-cross-run-memory-snapshot
# or
python scripts/generate_cross_run_memory_snapshot.py --run-id <run_id> --artifacts-dir artifacts
```
Compare two runs locally:

```bash
LEFT_RUN_ID=<run_id_a> RIGHT_RUN_ID=<run_id_b> make compare-runs
# or
python scripts/compare_research_runs.py --left-run-id <run_id_a> --right-run-id <run_id_b> --artifacts-dir artifacts
# epistemic-focused comparison (challenge/calibration/stress bundle deltas)
LEFT_BUNDLE=<bundle_a.json> RIGHT_BUNDLE=<bundle_b.json> make compare-epistemic-runs
```

Mode-parity and adapter-contract tooling:

```bash
RUN_ID=<run_id> make generate-mode-capability-manifest
RUN_ID=<run_id> make validate-adapter-contracts
RUN_ID=<run_id> make validate-structural-parity
RUN_ID=<run_id> make inspect-real-mode-readiness
LEFT_RUN_ID=<run_id_a> RIGHT_RUN_ID=<run_id_b> make compare-modes
```

Generate / inspect / validate research-program agenda artifacts:

```bash
RUN_ID=<run_id> make generate-research-agenda
RUN_ID=<run_id> make inspect-research-agenda
RUN_ID=<run_id> make inspect-top-action-queue
RUN_ID=<run_id> make validate-agenda-artifacts
LEFT_RUN_ID=<run_id_a> RIGHT_RUN_ID=<run_id_b> make compare-agenda-runs
```


Adversarial critic / alternate explanation tooling:

```bash
RUN_ID=<run_id> make generate-adversarial-critic-outputs
RUN_ID=<run_id> make inspect-alternate-explanations
RUN_ID=<run_id> make inspect-winner-survival-report
RUN_ID=<run_id> make validate-adversarial-artifacts
LEFT_RUN_ID=<run_id_a> RIGHT_RUN_ID=<run_id_b> make compare-adversarial-bundles
```

Generate / inspect / validate experiment-registry artifacts:

```bash
RUN_ID=<run_id> make generate-experiment-registry
RUN_ID=<run_id> make inspect-experiment-registry
RUN_ID=<run_id> make inspect-experiment-items
RUN_ID=<run_id> make inspect-experiment-queue
RUN_ID=<run_id> make validate-experiment-artifacts
LEFT_RUN_ID=<run_id_a> RIGHT_RUN_ID=<run_id_b> make compare-experiment-bundles
```

Run CI-safe e2e coverage for full fallback research execution:

```bash
make research-e2e
```

### Research artifacts produced per run

Each run writes artifacts under `artifacts/runs/<run_id>/`:
- `hypotheses.json` (candidate hypotheses + first-pass + revision fields + final scores + ranking + selected hypothesis id)
- `evidence_package.json` (source-aware evidence list with snippets, ranking metadata, and inclusion reasons)
- `synthesis.json` (first-pass synthesis + revision-stage synthesis_v2 + revision quality signals)
- `critique.json` (first-pass critique + critique-informed revision rescoring summary)
- `evidence_gap_records.json` (machine-readable evidence-gap detections with bounded follow-up/challenger suggestions)
- `followup_retrieval_results.json` (targeted support-seeking retrieval runs linked to gap IDs)
- `challenger_retrieval_results.json` (disconfirming/alternative-explanation retrieval runs linked to gap IDs)
- `readjudication_deltas.json` (before/after claim-level adjudication deltas after adaptive retrieval)
- `cross_run_memory_snapshot.json` (compact prior-run reusable memory: selected hypothesis, ranking, claim verdicts, unresolved claims, gaps, follow-up/challenger queries, stop/convergence)
- `reused_prior_run_items.json` (explicit reuse candidates chosen for this run: seed hypotheses, unresolved watchlist, optional gaps/queries)
- `carryover_unresolved_items.json` (lineage + status for prior unresolved items: remained unresolved / partially improved / resolved)
- `cross_run_delta_summary.json` (machine-readable current-vs-prior delta: reuse counts, verdict/confidence/stop-reason differences)
- `research_agenda.json` (agenda index linking source runs and agenda item IDs for unresolved/mixed/carryover/prior-revisit work)
- `agenda_items.json` (machine-readable agenda items with bounded next-best-action recommendations and rationale)
- `agenda_priority_scores.json` (transparent score components and final priority score per agenda item)
- `persistent_carryover_items.json` (promoted recurring unresolved categories: persistent open problems, repeated low-coverage gaps, repeated contradiction cases)
- `top_priority_action_queue.json` (bounded top queue for next run execution, default top-5)
- `program_summary.json` (compact research-program status: unresolved now, deferred set, persistent unresolved, and action queue)
- `experiment_registry.json` (machine-readable experiment registry index with explicit bounded claim-status ladder)
- `experiment_items.json` (claim verification/falsification/disambiguation/resolution test items + success/failure criteria + lineage)
- `claim_status_protocol.json` (per-claim machine-readable status progression protocol using the shared ladder)
- `upgrade_downgrade_rules.json` (explicit upgrade/downgrade conditions tied to artifact evidence signals)
- `experiment_queue.json` (bounded top experiment queue for next run execution)
- `experiment_program_summary.json` (top experiments, upgradeable claims, downgrade-risk claims, persistent unresolved lines, deferred experiments)
- `adversarial_critic_report.json` (bounded multi-role critic objections with machine-readable severity/status/provenance)
- `alternate_explanations.json` (bounded serious alternatives tied to unresolved claims, contradictions, weak coverage, and carryover lines)
- `anti_self_confirmation_report.json` (explicit anti-self-confirmation checks for strongest unresolved objection/alternate viability/winner change/penalty)
- `adversarial_score_summary.json` (transparent adversarial scoring: objection severity, alternate viability, self-confirmation risk, winner stability, confidence penalty)
- `winner_survival_report.json` (pre/post winner linkage, objections considered, alternatives considered, confidence reduction and winner-flip status)
- `final_result.json` (winning hypothesis + revision-aware ranking rationale + rejected alternatives archive)
- `run_summary.json` (artifact index + reproducibility metadata for run comparisons)

Artifact schema contract highlights (`artifact_schema_version=2026-03-research-quality-v3-epistemic`):
- `hypotheses`: each hypothesis includes first-pass fields plus revision outputs and `claim_ledger` entries (`supported` / `mixed` / `unresolved` / `unsupported`) with source-weighted support/contradiction scores, evidence coverage, contradiction severity, and hypothesis-level adjudication.
- `evidence_package`: ranked evidence entries with source identifiers, snippet/chunk summary, ranking metadata, inclusion reason, and backend metadata.
- `synthesis`: explicit findings (`claim`, `evidence_ids`, `confidence`) plus `per_hypothesis_synthesis`, `revision_stage` rows containing claim ledgers/adjudication summaries, and `revision_quality_signals`.
- `critique`: top-level checks plus `per_hypothesis_critique` and `revision_rescoring`.
- `final_result`: consolidated claims + revised hypothesis ranking metadata + `selected_claim_ledger` + machine-readable `epistemic_scorecard` (claim verdict totals, strongest support/contradiction evidence ids, and confidence rationale).
- `agenda_items` + `agenda_priority_scores`: explicit, bounded scoring formula inputs and machine-readable next-best-action labels (`retrieve_more_support`, `run_challenger_query`, `resolve_low_coverage`, `disambiguate_mechanism`, `revisit_rejected_hypothesis`, `rerun_with_prior_memory`, `defer_insufficient_signal`, `mark_persistently_unresolved`).
- `program_summary` + `top_priority_action_queue`: deterministic top-priority queue and concise what-next guidance for follow-up runs.
- `run_summary`: deterministic run metadata snapshot, artifact index, and mirrored epistemic scorecard for quick inspection.

`scripts/validate_run_artifacts.py` validates per-artifact contracts **and** cross-artifact consistency (run-id alignment, schema-version alignment, and synthesis evidence references).
`scripts/validate_agenda_program_artifacts.py` validates agenda/program contracts specifically.
`scripts/compare_research_runs.py` and `scripts/compare_research_agendas.py` include unified diffs plus agenda highlights (priority shifts, persistent unresolved deltas, action queue differences, and changed recommendations).

Claim archives continue to be written under `artifacts/claims/<archive_id>.json`.

### Fallback vs mixed/real behavior for research runs

- **Fallback:** end-to-end run works locally with in-memory retrieval/graph/memory adapters and explicit fallback mode reporting.
- **Mixed:** selected real planes may be active while others remain fallback; run artifacts still emit full structure.
- **Real:** all enabled real integrations may contribute; mode/status fields in diagnostics and run traces stay explicit.

## Runtime diagnostics

- `GET /health`
- `GET /diagnostics/runtime`
- `make diagnostics-fallback` / `make diagnostics-mixed` / `make diagnostics-real` (CLI JSON view per mode profile)

Each major plane now reports:
- `mode`
- `backend`
- `status`
- `last_error`
- `blocker`

Use `make inspect-fallback` / `make inspect-mixed` / `make inspect-real` to query live runtime diagnostics from `/diagnostics/runtime` and print a summary split into:
- `real right now`
- `fallback right now`
- `misconfigured right now`

The diagnostics are designed to answer: **what is real right now vs fallback right now?**

## Validation and smoke

```bash
# CI-safe fallback expectation
make validate-fallback

# Any-mode diagnostics (for fallback/mixed/real visibility)
make validate-any

# Real-mode gating (manual/external deps)
make validate-real

# End-to-end smoke per mode
make smoke-fallback
make smoke-mixed
make smoke-real

# HTTP-level smoke against a running API
make smoke-http-fallback
make smoke-http-mixed
make smoke-http-real
```

## Evaluation, benchmark, and regression harness (wave update)

Golden fixtures live in `benchmarks/golden/` and are intentionally small/CI-safe. They include:
- research document chunks + retrieval expectations
- diagnostics expectations across fallback/mixed/real env profiles
- causal estimator sanity ranges and required diagnostics fields

Run eval suites with:

```bash
# Fast (CI-safe): retrieval + causal + fallback/mixed diagnostics
make eval-fast

# Full local eval (includes real-profile diagnostics behavior checks)
make eval-full

# Regression check (strict comparison against golden fixtures)
make eval-regression

# Summary from latest artifact
make eval-summary

# Epistemic challenge-set + calibration + stress suite (fallback-safe)
make epistemic-challenge-suite

# Validate generated epistemic evaluation bundle
BUNDLE=artifacts/eval/epistemic/<suite_id>/epistemic_eval_bundle.json make validate-epistemic-artifacts

# Compare two epistemic evaluation bundles
LEFT_BUNDLE=artifacts/eval/epistemic/<suite_a>/epistemic_eval_bundle.json \
RIGHT_BUNDLE=artifacts/eval/epistemic/<suite_b>/epistemic_eval_bundle.json \
make compare-epistemic-runs
```

Artifacts are emitted to `artifacts/eval/`:
- `fast-eval-summary.json`
- `full-eval-summary.json`
- `regression-eval-summary.json`

Epistemic challenge-suite artifacts are emitted to `artifacts/eval/epistemic/<suite_id>/`:
- `challenge_set_results.json`
- `calibration_summary.json`
- `stress_test_summary.json`
- `epistemic_eval_bundle.json`

Phase 2J benchmark-governance artifacts are emitted per run in `artifacts/runs/<run_id>/`:
- `benchmark_corpus_manifest.json`
- `benchmark_results.json`
- `acceptance_gate_results.json`
- `promotion_decision_report.json`
- `trust_signal_summary.json`

Run benchmark/governance tooling with:

```bash
# Evaluate benchmark corpus against an existing run bundle
RUN_ID=<run_id> make run-benchmark-corpus

# Validate benchmark/governance artifact contracts
RUN_ID=<run_id> make validate-benchmark-artifacts

# Inspect acceptance gates + promotion decision + trust signals
RUN_ID=<run_id> make inspect-promotion-decision

# Compare benchmark bundles across two runs
LEFT_RUN_ID=<run_id_a> RIGHT_RUN_ID=<run_id_b> make compare-benchmark-bundles
```

Regression checks are designed to make it obvious when:
- retrieval relevance drops below golden thresholds
- diagnostics mode/status reporting changes unexpectedly
- fallback/mixed/real reporting behavior drifts
- causal payload shape/range sanity regresses

## CI/CD

- PR/main CI: `.github/workflows/ci.yml` (fast lint/unit/e2e + fallback-safe validation)
- PR/main CI eval regression lane: `.github/workflows/ci.yml` (`eval-regression`, uploads `artifacts/eval/`)
- Python 3.14 audit lane: `.github/workflows/ci.yml` (`python314-audit`, non-blocking, artifacts uploaded)
- Real-mode validation: `.github/workflows/validate-real.yml` (`workflow_dispatch`, gated)

## API

- `POST /ingest/documents`
- `POST /runs`
- `GET /runs/{run_id}`
- `GET /claims/{claim_id}`
- `POST /tools/execute`
- `GET /health`
- `GET /diagnostics/runtime`

## Operator control plane (phase 2M lifecycle/review/promotion execution)

This wave adds explicit machine-readable operator artifacts for run lifecycle, resumability, review queueing, and promotion execution. Lifecycle states are bounded (`created`, `running`, `paused`, `resumable`, `completed`, `review_required`, `promotable`, `promoted`, `blocked`, `archived`) and transitions are written to `lifecycle_transition_log.json` per run.

Key commands:

```bash
# inspect global run registry
make inspect-run-registry

# inspect resumability set (or a single run with scripts/operator_tools.py resumable --run-id <run_id>)
make inspect-resumable-runs

# inspect review queue (or per-run review packet with scripts/operator_tools.py review --run-id <run_id>)
make inspect-review-packets

# inspect promotion execution report for one run
RUN_ID=<run_id> make inspect-promotion-execution

# validate full operator/lifecycle artifact bundle for one run
RUN_ID=<run_id> make validate-operator-artifacts

# compare operator bundles between runs
LEFT_RUN_ID=<run_id_a> RIGHT_RUN_ID=<run_id_b> make compare-operator-bundles
```


## Phase 2N hardening commands

- Replay a run bundle deterministically:
  - `python scripts/replay_run_bundle.py --source-run-id <run_id> --artifacts-dir artifacts`
- Validate bundle integrity from manifest:
  - `python scripts/validate_bundle_integrity.py --run-id <run_id> --artifacts-dir artifacts`
- Inspect hardening reports:
  - `python scripts/inspect_hardening_reports.py --run-id <run_id> --report recovery --artifacts-dir artifacts`
  - `python scripts/inspect_hardening_reports.py --run-id <run_id> --report performance --artifacts-dir artifacts`
  - `python scripts/inspect_hardening_reports.py --run-id <run_id> --report release --artifacts-dir artifacts`

Each run now emits `replay_report`, `recovery_report`, `artifact_bundle_manifest`, `schema_version_registry`, `performance_budget_report`, and `release_readiness_report` artifacts with explicit schema/version and lineage metadata.

## Phase 2O release-candidate audit commands

Final-wave artifacts add canonicalization and compatibility visibility without removing fallback defaults.

```bash
# generate final release-candidate artifacts for one run
RUN_ID=<run_id> make release-candidate-audit

# inspect final release-candidate status and dimensions
RUN_ID=<run_id> make inspect-release-candidate

# inspect compatibility/migration checks
RUN_ID=<run_id> make inspect-compatibility-checks

# inspect canonical field mappings used to collapse redundant semantics
RUN_ID=<run_id> make inspect-canonical-field-map

# inspect operator workflow summary (run/validate/review/promote/replay/release readiness)
RUN_ID=<run_id> make inspect-operator-workflow

# canonical regression compare for operator/release bundles
LEFT_RUN_ID=<run_id_a> RIGHT_RUN_ID=<run_id_b> make compare-release-bundles
```

New run-level artifacts: `canonical_field_map`, `compatibility_check_report`, `operator_workflow_summary`, and `release_candidate_report`.

## Phase 2P final release sweep commands

Use the bounded smoke matrix to exercise the final local-first release path and emit a machine-readable polish report:

```bash
# run bounded release smoke matrix (auto-selects/creates a run when RUN_ID is omitted)
make release-smoke-matrix

# inspect most recent release-polish report (or set REPORT=<path>)
make inspect-release-polish
```

Canonical top-level operator aliases are also available for discoverability while preserving existing targets:

```bash
make run
RUN_ID=<run_id> make validate
LEFT_RUN_ID=<run_a> RIGHT_RUN_ID=<run_b> make compare
RUN_ID=<run_id> make benchmark
make review
RUN_ID=<run_id> make promote
SOURCE_RUN_ID=<run_id> make replay
# (or use RUN_ID=<run_id> make replay for consistency with other aliases)
RUN_ID=<run_id> make release-status
```

## Phase 3A locked-stack audit (free-first + MCP)

## Start here (operator quick path)

Use this minimal flow to verify free-first mode and release readiness without guessing:

```bash
# 1) doctor: refresh probes + get concise healthy/partial/blocked counts
make doctor

# 2) validate free-mode runtime truth artifact + required-stack status
make validate-free-mode-runtime

# 3) release check (requires a run id)
RUN_ID=<run_id> make release-status
```

What this answers quickly:
- **Is the repo free-first configured?** Check `cost_governance_report.json` and `cost_governance_runtime_truth_report.json`.
- **Is free mode runtime-proven?** Check `free_mode_runtime_proof.json` (`free_mode_runtime_proven_for_core_stack`).
- **What is still partial?** See `summary.probe_partial` + lane-specific reasons in `component_health_matrix.json`.
- **What should I run next?** `make doctor` and `make quickstart-check` print exact next actions.

Machine-readable audit artifacts are generated at `artifacts/locked_stack/`:
- `stack_contract_report.json`
- `component_health_matrix.json`
- `cost_governance_report.json`
- `cost_governance_runtime_truth_report.json`
- `mcp_capability_manifest.json`
- `mcp_tool_health_report.json`
- `free_mode_runtime_proof.json`

Free-first defaults in this wave:
- Local/self-hosted defaults stay enabled first (LanceDB, DuckDB, OpenEvolve, Docker-bounded executor, bounded Open Interpreter).
- Optional/cost-bearing paths are explicit and disabled by default where applicable (Qwen3.5-9B benchmark branch, Leanstral).
- Langfuse remains optional with explicit noop fallback mode when not enabled.

Locked-stack inspection commands:

```bash
make inspect-stack-contract
make inspect-component-health
make inspect-cost-governance
make inspect-mcp-health
make validate-locked-stack
make validate-free-mode-runtime
make doctor
make quickstart-check
# optional runtime-sensitive probes (explicit opt-in)
python scripts/locked_stack.py validate-locked-stack --with-probes
python scripts/locked_stack.py probe-components
```

Static vs runtime truthfulness:
- Contract generation is static and side-effect-light by default.
- Runtime-sensitive checks only run when `--with-probes` or `probe-components` is used.
- MCP readiness is reported as manifest/command-present unless full runtime wiring is proven.

Component status interpretation:
- `healthy`: runtime probe executed and validation path passed.
- `partial`: probe executed but full runtime-proof criteria not met (or bounded CI limitation).
- `config_only`: component is configured in contract but not runtime-probed.
- `blocked`: runtime probe executed but component could not be reached/validated.
- `optional_missing` / `benchmark_only` / `unproven`: explicit non-core states.

`validate-free-mode-runtime` runs the bounded probe set, refreshes health/cost/MCP artifacts, writes `free_mode_runtime_proof.json`, and prints an operator summary indicating whether the required locked stack is honestly runtime-proven in free mode.

MCP-exposed tools/resources (stdio-first local compatibility):
- run compare
- release smoke matrix
- inspect release-polish report
- validate artifacts
- inspect release-candidate status
- replay run bundle
- inspect operator workflow summary
- inspect stack contract/component health/cost governance reports
