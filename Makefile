.PHONY: install install-locked-dev install-locked-full dev test lint ingest smoke \
	validate-fallback validate-real validate-any diagnostics diagnostics-fallback diagnostics-mixed diagnostics-real \
	inspect-runtime inspect-fallback inspect-mixed inspect-real \
	boot-fallback boot-mixed boot-real down-stack \
	smoke-fallback smoke-mixed smoke-real smoke-http-fallback smoke-http-mixed smoke-http-real \
	research-fallback inspect-research research-e2e \
	research-hypothesis-fallback inspect-ranked-hypotheses validate-hypothesis-artifacts \
	research-revision-fallback inspect-revision-outputs validate-revision-artifacts \
	research-adaptive-fallback inspect-evidence-gaps inspect-readjudication-deltas validate-adaptive-artifacts \
	validate-run-artifacts validate-epistemic-artifacts compare-runs compare-epistemic-runs \
	generate-mode-capability-manifest validate-adapter-contracts validate-structural-parity inspect-real-mode-readiness compare-modes \
	inspect-claim-ledger inspect-cross-run-memory generate-cross-run-memory-snapshot validate-cross-run-artifacts \
	generate-research-agenda inspect-research-agenda inspect-top-action-queue validate-agenda-artifacts compare-agenda-runs \
	generate-experiment-registry inspect-experiment-registry inspect-experiment-items inspect-experiment-queue validate-experiment-artifacts compare-experiment-bundles \
	run-benchmark-corpus validate-benchmark-artifacts inspect-promotion-decision compare-benchmark-bundles \
	generate-adversarial-critic-outputs inspect-alternate-explanations inspect-winner-survival-report validate-adversarial-artifacts compare-adversarial-bundles \
	inspect-run-registry inspect-resumable-runs inspect-review-packets inspect-promotion-execution \
	confidence-status \
	validate-operator-artifacts compare-operator-bundles \
	replay-run-bundle validate-bundle-integrity inspect-recovery-report inspect-performance-budget inspect-release-readiness compare-hardening-bundles \
	release-candidate-audit inspect-release-candidate inspect-compatibility-checks inspect-canonical-field-map inspect-operator-workflow compare-release-bundles \
	release-smoke-matrix inspect-release-polish \
	run validate compare benchmark review promote replay release-status \
	eval-fast eval-full eval-regression eval-summary \
	epistemic-challenge-suite validate-epistemic-eval-artifacts compare-epistemic-eval-runs \
	inspect-stack-contract inspect-component-health inspect-cost-governance inspect-mcp-health validate-locked-stack probe-components validate-free-mode-runtime validate-real-runtime elite-check start-here setup-check clear-core-partials bootstrap-core-runtime verify-core-runtime runtime-dashboard machine-ready install-systemd-helpers

install:
	python -m pip install -e .[dev]


install-locked-dev:
	python -m pip install -c requirements/py313-dev-lock.txt -e .[dev]

install-locked-full:
	python -m pip install -c requirements/py313-all-extras-lock.txt -e .[dev,retrieval,graph,memory,causal,observability]

dev:
	uvicorn services.api.main:app --host 0.0.0.0 --port 8000 --reload

test:
	pytest -q

lint:
	ruff check services tests scripts

ingest:
	python scripts/ingest_seed_corpus.py

smoke:
	python scripts/smoke_test.py

validate-any:
	python scripts/validate_integrations.py --expect any

validate-fallback:
	python scripts/validate_integrations.py --expect fallback

validate-real:
	python scripts/validate_integrations.py --expect real

diagnostics:
	python scripts/runtime_stack.py diagnostics --mode fallback

diagnostics-fallback:
	python scripts/runtime_stack.py diagnostics --mode fallback

diagnostics-mixed:
	python scripts/runtime_stack.py diagnostics --mode mixed

diagnostics-real:
	python scripts/runtime_stack.py diagnostics --mode real

inspect-runtime:
	python scripts/runtime_stack.py inspect --mode fallback

inspect-fallback:
	python scripts/runtime_stack.py inspect --mode fallback

inspect-mixed:
	python scripts/runtime_stack.py inspect --mode mixed

inspect-real:
	python scripts/runtime_stack.py inspect --mode real

boot-fallback:
	python scripts/runtime_stack.py boot --mode fallback

boot-mixed:
	python scripts/runtime_stack.py boot --mode mixed

boot-real:
	python scripts/runtime_stack.py boot --mode real

down-stack:
	python scripts/runtime_stack.py down

smoke-fallback:
	python scripts/runtime_stack.py smoke --mode fallback

smoke-mixed:
	python scripts/runtime_stack.py smoke --mode mixed

smoke-real:
	python scripts/runtime_stack.py smoke --mode real

smoke-http-fallback:
	python scripts/runtime_smoke.py --mode fallback

smoke-http-mixed:
	python scripts/runtime_smoke.py --mode mixed

smoke-http-real:
	python scripts/runtime_smoke.py --mode real

eval-fast:
	python scripts/eval_harness.py fast

eval-full:
	python scripts/eval_harness.py full

eval-regression:
	python scripts/eval_harness.py regression

eval-summary:
	python scripts/eval_harness.py summary --input artifacts/eval/fast-eval-summary.json


research-fallback:
	python scripts/run_research_cycle.py --query "What is the causal impact of treatment on outcomes?" --project-id fallback-wave

research-hypothesis-fallback:
	python scripts/run_research_cycle.py --query "What is the causal impact of treatment on outcomes?" --project-id hypothesis-wave

research-revision-fallback:
	python scripts/run_research_cycle.py --query "What is the causal impact of treatment on outcomes?" --project-id revision-wave

research-adaptive-fallback:
	python scripts/run_research_cycle.py --query "What is the causal impact of treatment on outcomes?" --project-id adaptive-wave

inspect-research:
	python scripts/inspect_research_run.py --run-id $${RUN_ID:?set RUN_ID=<run_id>}

inspect-ranked-hypotheses:
	python scripts/inspect_ranked_hypotheses.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

validate-hypothesis-artifacts:
	python scripts/validate_run_artifacts.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

inspect-revision-outputs:
	python scripts/inspect_revision_outputs.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

inspect-evidence-gaps:
	python scripts/inspect_evidence_gaps.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

inspect-readjudication-deltas:
	python scripts/inspect_readjudication_deltas.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

validate-revision-artifacts:
	python scripts/validate_run_artifacts.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

validate-adaptive-artifacts:
	python scripts/validate_adaptive_reasoning_artifacts.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

validate-run-artifacts:
	python scripts/validate_run_artifacts.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

compare-runs:
	python scripts/compare_research_runs.py --left-run-id $${LEFT_RUN_ID:?set LEFT_RUN_ID=<run_id>} --right-run-id $${RIGHT_RUN_ID:?set RIGHT_RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

generate-mode-capability-manifest:
	python scripts/mode_tools.py manifest --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

validate-adapter-contracts:
	python scripts/mode_tools.py contracts --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

validate-structural-parity:
	python scripts/mode_tools.py parity --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

inspect-real-mode-readiness:
	python scripts/mode_tools.py readiness --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

compare-modes:
	python scripts/mode_tools.py compare --left-run-id $${LEFT_RUN_ID:?set LEFT_RUN_ID=<run_id>} --right-run-id $${RIGHT_RUN_ID:?set RIGHT_RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

research-e2e:
	pytest -q tests/e2e/test_research_cycle_fallback.py

inspect-claim-ledger:
	python scripts/inspect_claim_ledger.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

validate-epistemic-artifacts:
	python scripts/validate_epistemic_eval_artifacts.py --bundle $${BUNDLE:?set BUNDLE=<path_to_epistemic_eval_bundle.json>}

compare-epistemic-runs:
	python scripts/compare_epistemic_runs.py --left-bundle $${LEFT_BUNDLE:?set LEFT_BUNDLE=<bundle.json>} --right-bundle $${RIGHT_BUNDLE:?set RIGHT_BUNDLE=<bundle.json>}


epistemic-challenge-suite:
	python scripts/run_epistemic_challenge_suite.py --output-dir $${OUTPUT_DIR:-artifacts/eval/epistemic}

validate-epistemic-eval-artifacts:
	python scripts/validate_epistemic_eval_artifacts.py --bundle $${BUNDLE:?set BUNDLE=<path_to_epistemic_eval_bundle.json>}

compare-epistemic-eval-runs:
	python scripts/compare_epistemic_runs.py --left-bundle $${LEFT_BUNDLE:?set LEFT_BUNDLE=<bundle.json>} --right-bundle $${RIGHT_BUNDLE:?set RIGHT_BUNDLE=<bundle.json>}


generate-cross-run-memory-snapshot:
	python scripts/generate_cross_run_memory_snapshot.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

inspect-cross-run-memory:
	python scripts/inspect_cross_run_memory.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

validate-cross-run-artifacts:
	python scripts/validate_run_artifacts.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

generate-research-agenda:
	python scripts/generate_research_agenda.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts} --write

inspect-research-agenda:
	python scripts/inspect_research_agenda.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

inspect-top-action-queue:
	python scripts/inspect_top_action_queue.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

validate-agenda-artifacts:
	python scripts/validate_agenda_program_artifacts.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

compare-agenda-runs:
	python scripts/compare_research_agendas.py --left-run-id $${LEFT_RUN_ID:?set LEFT_RUN_ID=<run_id>} --right-run-id $${RIGHT_RUN_ID:?set RIGHT_RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}


generate-experiment-registry:
	python scripts/generate_research_agenda.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts} --write

inspect-experiment-registry:
	python scripts/inspect_experiment_registry.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

inspect-experiment-items:
	python scripts/inspect_experiment_items.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

inspect-experiment-queue:
	python scripts/inspect_experiment_queue.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

validate-experiment-artifacts:
	python scripts/validate_experiment_artifacts.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

compare-experiment-bundles:
	python scripts/compare_experiment_bundles.py --left-run-id $${LEFT_RUN_ID:?set LEFT_RUN_ID=<run_id>} --right-run-id $${RIGHT_RUN_ID:?set RIGHT_RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}
run-benchmark-corpus:
	python scripts/run_benchmark_corpus.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

validate-benchmark-artifacts:
	python scripts/validate_benchmark_artifacts.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

inspect-promotion-decision:
	python scripts/inspect_promotion_decision.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

compare-benchmark-bundles:
	python scripts/compare_benchmark_bundles.py --left-run-id $${LEFT_RUN_ID:?set LEFT_RUN_ID=<run_id>} --right-run-id $${RIGHT_RUN_ID:?set RIGHT_RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}


generate-adversarial-critic-outputs:
	python scripts/generate_adversarial_outputs.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts} --write

inspect-alternate-explanations:
	python scripts/inspect_alternate_explanations.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

inspect-winner-survival-report:
	python scripts/inspect_winner_survival.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

validate-adversarial-artifacts:
	python scripts/validate_adversarial_artifacts.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

compare-adversarial-bundles:
	python scripts/compare_adversarial_bundles.py --left-run-id $${LEFT_RUN_ID:?set LEFT_RUN_ID=<run_id>} --right-run-id $${RIGHT_RUN_ID:?set RIGHT_RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

inspect-run-registry:
	python scripts/operator_tools.py registry --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

inspect-resumable-runs:
	python scripts/operator_tools.py resumable --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

inspect-review-packets:
	python scripts/operator_tools.py review --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

inspect-promotion-execution:
	python scripts/operator_tools.py promotion --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

validate-operator-artifacts:
	python scripts/operator_tools.py validate --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

compare-operator-bundles:
	python scripts/operator_tools.py compare --left-run-id $${LEFT_RUN_ID:?set LEFT_RUN_ID=<run_id>} --right-run-id $${RIGHT_RUN_ID:?set RIGHT_RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}


replay-run-bundle:
	python scripts/replay_run_bundle.py --source-run-id $${SOURCE_RUN_ID:?set SOURCE_RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

validate-bundle-integrity:
	python scripts/validate_bundle_integrity.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

inspect-recovery-report:
	python scripts/inspect_hardening_reports.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --report recovery --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

inspect-performance-budget:
	python scripts/inspect_hardening_reports.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --report performance --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

inspect-release-readiness:
	python scripts/inspect_hardening_reports.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --report release --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

compare-hardening-bundles:
	python scripts/compare_research_runs.py --left-run-id $${LEFT_RUN_ID:?set LEFT_RUN_ID=<run_id>} --right-run-id $${RIGHT_RUN_ID:?set RIGHT_RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

release-candidate-audit:
	python scripts/release_candidate_audit.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

inspect-release-candidate:
	python scripts/operator_tools.py release --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

inspect-compatibility-checks:
	python scripts/operator_tools.py compatibility --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

inspect-canonical-field-map:
	python scripts/operator_tools.py canonical-map --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

inspect-operator-workflow:
	python scripts/operator_tools.py workflow --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

compare-release-bundles:
	python scripts/operator_tools.py regression --left-run-id $${LEFT_RUN_ID:?set LEFT_RUN_ID=<run_id>} --right-run-id $${RIGHT_RUN_ID:?set RIGHT_RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

release-smoke-matrix:
	python scripts/release_smoke_matrix.py --artifacts-dir $${ARTIFACTS_DIR:-artifacts} $${RUN_ID:+--run-id $$RUN_ID} $${COMPARE_RUN_ID:+--compare-run-id $$COMPARE_RUN_ID}

inspect-release-polish:
	python scripts/inspect_release_polish_report.py --artifacts-dir $${ARTIFACTS_DIR:-artifacts} $${REPORT:+--report $$REPORT}

# Canonical operator-facing aliases for final release workflow discoverability.
run:
	python scripts/run_research_cycle.py --query "$${QUERY:-What is the causal impact of treatment on outcomes?}" --project-id $${PROJECT_ID:-fallback-wave}

validate:
	python scripts/validate_run_artifacts.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

compare:
	python scripts/compare_research_runs.py --left-run-id $${LEFT_RUN_ID:?set LEFT_RUN_ID=<run_id>} --right-run-id $${RIGHT_RUN_ID:?set RIGHT_RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

benchmark:
	python scripts/run_benchmark_corpus.py --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

review:
	python scripts/operator_tools.py review --artifacts-dir $${ARTIFACTS_DIR:-artifacts} $${RUN_ID:+--run-id $$RUN_ID}

promote:
	python scripts/operator_tools.py promotion --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

replay:
	python scripts/replay_run_bundle.py --source-run-id $${SOURCE_RUN_ID:-$${RUN_ID:?set SOURCE_RUN_ID=<run_id> or RUN_ID=<run_id>}} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

release-status:
	python scripts/operator_tools.py release --run-id $${RUN_ID:?set RUN_ID=<run_id>} --artifacts-dir $${ARTIFACTS_DIR:-artifacts}

inspect-stack-contract:
	python scripts/locked_stack.py inspect-stack-contract

inspect-component-health:
	python scripts/locked_stack.py inspect-component-health

inspect-cost-governance:
	python scripts/locked_stack.py inspect-cost-governance

inspect-mcp-health:
	python scripts/locked_stack.py inspect-mcp-health

validate-locked-stack:
	python scripts/locked_stack.py validate-locked-stack

probe-components:
	python scripts/locked_stack.py probe-components

validate-free-mode-runtime:
	python scripts/locked_stack.py validate-free-mode-runtime

validate-real-runtime:
	python scripts/locked_stack.py validate-real-runtime

elite-check:
	python scripts/locked_stack.py elite-check

start-here:
	python scripts/locked_stack.py start-here

setup-check:
	python scripts/locked_stack.py setup-check

doctor:
	python scripts/locked_stack.py doctor

quickstart-check:
	python scripts/locked_stack.py quickstart-check

confidence-status:
	python scripts/operator_tools.py confidence-status --artifacts-dir $${ARTIFACTS_DIR:-artifacts} $${RUN_ID:+--run-id $$RUN_ID}

clear-core-partials:
	python scripts/locked_stack.py clear-core-partials

bootstrap-core-runtime:
	python scripts/locked_stack.py bootstrap-core-runtime

verify-core-runtime:
	python scripts/locked_stack.py verify-core-runtime

runtime-dashboard:
	python scripts/locked_stack.py runtime-dashboard

machine-ready:
	python scripts/locked_stack.py machine-ready

install-systemd-helpers:
	python scripts/install_systemd_helpers.py
