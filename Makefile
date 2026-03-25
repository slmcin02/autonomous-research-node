.PHONY: install dev test lint ingest smoke validate-fallback validate-real

install:
	python -m pip install -e .[dev]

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

validate-fallback:
	python scripts/validate_integrations.py --expect fallback

validate-real:
	python scripts/validate_integrations.py --expect real
