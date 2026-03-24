#!/usr/bin/env bash
set -euo pipefail
python -m pip install -e .[dev]
python scripts/ingest_seed_corpus.py
python scripts/smoke_test.py
