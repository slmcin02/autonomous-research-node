# Evaluation and Regression Runbook

This runbook defines the reproducible benchmark lane for autonomous-research-node.

## Scope

The harness validates four areas:
1. retrieval quality over a small golden corpus
2. diagnostics correctness for fallback/mixed/real runtime profiles
3. causal output sanity (payload shape + value ranges)
4. regression signaling via strict expected thresholds/statuses

## Golden corpus

Fixtures are in `benchmarks/golden/`:
- `retrieval_documents.json`: compact research-style chunk corpus
- `retrieval_expectations.json`: query-to-expected-hit assertions
- `diagnostics_expectations.json`: mode/status expectations per runtime profile
- `causal_expectations.json`: mandatory fields and sanity ranges for causal outputs

## Commands

```bash
# fast CI-safe lane
python scripts/eval_harness.py fast --output-dir artifacts/eval

# full local lane (includes real-profile diagnostics behavior)
python scripts/eval_harness.py full --output-dir artifacts/eval

# regression lane (strict checks for drift)
python scripts/eval_harness.py regression --output-dir artifacts/eval

# concise summary for any generated artifact
python scripts/eval_harness.py summary --input artifacts/eval/regression-eval-summary.json
```

Equivalent Make targets:
- `make eval-fast`
- `make eval-full`
- `make eval-regression`
- `make eval-summary`

## CI behavior

The `eval-regression` CI job runs `fast` + `regression` suites and uploads `artifacts/eval/`.

## Epistemic challenge-set calibration lane (fallback-safe)

Run:

```bash
python scripts/run_epistemic_challenge_suite.py --output-dir artifacts/eval/epistemic
```

This produces per-suite artifacts under `artifacts/eval/epistemic/<suite_id>/`:
- `challenge_set_results.json` (fixture-by-fixture outcomes and expected-check status)
- `calibration_summary.json` (verdict accuracy, confidence-range compliance, overconfidence and unsupported-high-confidence rates)
- `stress_test_summary.json` (perturbation outcomes for contradiction/coverage/noise stress)
- `epistemic_eval_bundle.json` (machine-readable combined artifact)

Validation + comparison:

```bash
python scripts/validate_epistemic_eval_artifacts.py --bundle artifacts/eval/epistemic/<suite_id>/epistemic_eval_bundle.json
python scripts/compare_epistemic_runs.py --left-bundle <left_bundle.json> --right-bundle <right_bundle.json>
```
This keeps default CI runtime low while preserving machine-readable comparison output.

## Notes on runtime modes

- Fallback and mixed profiles are expected to pass in CI-safe local environments.
- Real profile is evaluated for explicit diagnostics behavior even when external services are unavailable.
- Any blockers must be surfaced in mode/status/error fields (never silently downgraded).


## End-to-end fallback research execution

The repository now includes a CI-safe, full-cycle fallback research test that validates:
- intake/query flow
- retrieval evidence packaging
- graph context enrichment
- synthesis + critique generation
- archive artifact emission

Commands:

```bash
# focused e2e research-cycle check
pytest -q tests/e2e/test_research_cycle_fallback.py

# equivalent make target
make research-e2e

# manual full-cycle run
python scripts/run_research_cycle.py --query "What is the causal impact of treatment on outcomes?" --project-id fallback-wave
```
