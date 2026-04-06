# Reproducible Environment Locking (Phase 3O)

Canonical locking approach: **pip-tools compiled lock files**.

## Lock files

- `requirements/py313-dev-lock.txt`
  - Baseline lock for day-to-day development and CI-safe work.
- `requirements/py313-all-extras-lock.txt`
  - Full lock for optional extras and self-hosted/full-machine validation.

## Python policy (preserved)

- Primary supported runtime: **Python 3.13.x**
- Python 3.14 remains **audit/experimental** and non-blocking.

## Install from lock

```bash
# Dev baseline lock
make install-locked-dev

# Full optional-extras lock
make install-locked-full
```

Equivalent direct commands:

```bash
python -m pip install -c requirements/py313-dev-lock.txt -e .[dev]
python -m pip install -c requirements/py313-all-extras-lock.txt -e .[dev,retrieval,graph,memory,causal,observability]
```

## Refresh lock files intentionally

```bash
python -m pip install pip-tools
python -m piptools compile pyproject.toml --extra dev --output-file requirements/py313-dev-lock.txt
python -m piptools compile pyproject.toml --extra dev --extra retrieval --extra graph --extra memory --extra causal --extra observability --output-file requirements/py313-all-extras-lock.txt
```

Refreshes should be done on Python 3.13.x to keep the lock lane aligned with the primary runtime.
