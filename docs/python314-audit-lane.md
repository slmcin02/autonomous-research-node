# Python 3.14 Audit Lane (Experimental)

## Policy

- Official runtime baseline remains **Python 3.13**.
- Python **3.14** is an **audit/experimental lane** only.
- Promotion from 3.13 to 3.14 requires:
  1. lint passes,
  2. unit/e2e tests pass,
  3. fallback validation passes,
  4. each optional extra group (`retrieval`, `graph`, `memory`, `causal`, `observability`) is `confirmed_good`,
  5. dependency classification has no unresolved `blocked` or `uncertain` entries.

## CI lanes

### Fast telemetry in main CI

- Workflow: `.github/workflows/ci.yml`
- Job: `python314-audit`
- Behavior: `continue-on-error: true` (non-blocking telemetry lane)
- Coverage:
  - core lint/tests/fallback validation,
  - optional extra audit for all tracked groups,
  - JSON report + per-group install/runtime logs.

### Manual deep optional-extras audit

- Workflow: `.github/workflows/python314-optional-extras-audit.yml`
- Trigger: `workflow_dispatch`
- Behavior: non-blocking matrix over `retrieval`, `graph`, `memory`, `causal`, `observability`
- Coverage:
  - installs one optional extra per matrix job on Python 3.14,
  - runs per-group runtime import/adaptor smoke checks,
  - uploads per-group report and logs.

## Audit artifact

The lane emits `python314-audit-report.json` with:

- lint/test/fallback check status
- dependency compatibility classification:
  - `confirmed_good`
  - `uncertain`
  - `blocked`
- optional extras per-group audit result (`optional_extras_audit.results`), including:
  - `status` per group (`confirmed_good`, `uncertain`, `blocked`)
  - `blockers`
  - `failing_package` when pip resolution/install fails
  - `failing_step` (exact command/step that failed)
  - `blocker_type` (`install` vs `runtime`)
  - `blocker_details` with machine-readable root-cause hints:
    - `failing_requirement`
    - `failing_command_or_step`
    - `resolver_detail`
    - `blocker_family` (`dowhy`, `econml`, `pandas`, `transitive_dependency_mismatch`, `build_runtime_incompatibility`, `version_specifier_issue`)
    - `blocker_origin` (`temporary_ecosystem_lag` vs `repo_local_or_unknown`)
    - `likely_cause`
    - `ecosystem_lag_likely` vs `repo_local_issue_likely`
  - exact log file for install and runtime step failures
- blockers summary
- promotion recommendation (`keep_python_3_13` or `ready_to_consider_python_3_14`)

Common logs:
- `python314-lint.log`
- `python314-tests.log`
- `python314-validate-fallback.log`
- `python314-extra-<group>-install.log`
- `python314-extra-<group>-runtime-<n>.log`

## Current decision rule

- Keep **Python 3.13** as official baseline until every tracked optional extra group is `confirmed_good` and blockers are cleared.
- If any group is `uncertain` or `blocked`, recommendation must stay `keep_python_3_13`.

## Contributor recommendation

Use Python **3.13.x** for day-to-day development and CI expectations.
Treat Python 3.14 lane output as readiness telemetry, not as baseline promotion.

## Causal extra blocker status (focused)

- **Wave outcome:** **partially resolved**.
  - Reporting and diagnostics are now precise and machine-readable.
  - Causal on Python 3.14 is still blocked until upstream dependency metadata changes.
- **Current state (as of 2026-03-26):** `causal` remains **blocked** on Python 3.14 in environments requiring `dowhy>=0.12`.
- **Root cause classification:** install-time dependency blocker (not runtime-only).
- **Exact failing command:** `python -m pip install -e .[causal]`.
- **Exact failing requirement:** `dowhy>=0.12`.
- **Exact failing resolver step:** `python_requires_filtering`.
- **Observed resolver evidence:** rejected versions can include entries such as `0.14 Requires-Python >=3.9,<3.14`, which excludes Python 3.14.
- **Audit payload fields to inspect:**
  - `failing_package`
  - `failing_package_name`
  - `failing_specifier`
  - `failing_command_step`
  - `failing_command_or_step`
  - `failing_resolver_step`
  - `blocker_family`
  - `blocker_origin`
  - `resolver_rejected_versions`
  - `blocker_type` (`install` vs `runtime`)
  - `likely_cause` + `ecosystem_lag_likely` / `repo_local_issue_likely`
- **Interpretation:** likely temporary ecosystem lag in upstream causal tooling (currently centered on `dowhy` Python-version constraints), not a fallback-mode or baseline-policy issue in this repository.
