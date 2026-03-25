#!/usr/bin/env bash
set -euo pipefail

python - <<'PY'
import sys
if sys.version_info < (3, 13):
    raise SystemExit("Python >=3.13 is required for bootstrap_dev.sh (3.13 baseline, 3.14 audit lane supported)")
PY

MODE="${1:-fallback}"
case "$MODE" in
  fallback)
    ENV_FILE="env/fallback.env"
    EXTRA=""
    EXPECT="fallback"
    ;;
  mixed)
    ENV_FILE="env/mixed.env"
    EXTRA=".[retrieval,graph]"
    EXPECT="any"
    ;;
  real)
    ENV_FILE="env/real.env"
    EXTRA=".[retrieval,graph,memory,causal,observability]"
    EXPECT="real"
    ;;
  *)
    echo "Usage: $0 [fallback|mixed|real]"
    exit 2
    ;;
esac

python -m pip install -e .[dev]${EXTRA}
set -a
source "$ENV_FILE"
set +a

python scripts/ingest_seed_corpus.py
python scripts/validate_integrations.py --expect "$EXPECT"
python scripts/smoke_test.py

echo "Bootstrapped mode=$MODE with $ENV_FILE"
