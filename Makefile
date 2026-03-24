.PHONY: install dev test ingest smoke

install:
	python -m pip install -e .[dev]

dev:
	uvicorn services.api.main:app --host 0.0.0.0 --port 8000 --reload

test:
	pytest -q

ingest:
	python scripts/ingest_seed_corpus.py

smoke:
	python scripts/smoke_test.py
