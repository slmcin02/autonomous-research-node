# Python 3.14 promotion-readiness audit

## Current policy
- Official baseline remains **Python 3.13**.
- Python 3.14 is an **audit lane** until all checks pass with no blockers.

## What the audit checks
Run:

```bash
make validate-py314-audit
```

This executes `scripts/python314_audit.py` and writes `python314-audit.json`.

The report includes:
1. Lint status on current interpreter.
2. Unit/e2e test status on current interpreter.
3. Fallback validation status on current interpreter.
4. Dependency compatibility categories for Python 3.14:
   - `confirmed_good`: installed package metadata includes Python 3.14.
   - `uncertain`: package is not installed in the current environment.
   - `blocked`: installed package metadata excludes Python 3.14.

## Promotion rule
Promote to Python 3.14 **only** when:
- lint passes,
- tests pass,
- fallback validation passes,
- and dependency blockers are zero.

Until then, keep Python 3.13 as baseline in CI and contributor guidance.
