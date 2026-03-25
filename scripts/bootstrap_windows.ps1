python -c "import sys; raise SystemExit('Python >=3.13 is required for bootstrap_windows.ps1 (3.13 baseline, 3.14 audit lane supported)') if sys.version_info < (3, 13) else None"
python -m pip install -e .[dev]
python scripts/ingest_seed_corpus.py
python scripts/smoke_test.py
