# Python 3.14 Audit Lane (Experimental)

## Policy

- Official runtime baseline remains **Python 3.13**.
- Python **3.14** is an **audit/experimental lane** only.
- Promotion from 3.13 to 3.14 requires:
  1. lint passes,
  2. unit/e2e tests pass,
  3. fallback validation passes,
  4. dependency classification has no `blocked` or unresolved `uncertain` entries.

## CI lane

- Workflow: `.github/workflows/ci.yml`
- Job: `python314-audit`
- Behavior: `continue-on-error: true` (non-blocking telemetry lane)

## Audit artifact

The lane emits `python314-audit-report.json` with:

- lint/test/fallback check status
- dependency compatibility classification:
  - `confirmed_good`
  - `uncertain`
  - `blocked`
- blockers summary
- promotion recommendation (`keep_python_3_13` or `candidate_for_python_3_14`)

Auxiliary logs are also uploaded:
- `python314-lint.log`
- `python314-tests.log`
- `python314-validate-fallback.log`

## Contributor recommendation

Use Python **3.13.x** for day-to-day development and CI expectations.
Treat Python 3.14 lane output as readiness telemetry, not as baseline promotion.
