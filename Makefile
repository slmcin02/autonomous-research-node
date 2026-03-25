.PHONY: help install dev test ingest smoke validate validate-fallback validate-real run-fallback run-real ci

help:
	@echo "Available targets:"
	@echo "  install            Install base + dev dependencies"
	@echo "  dev                Run local API in reload mode"
	@echo "  test               Run pytest suite"
	@echo "  ingest             Seed corpus"
	@echo "  smoke              Run smoke pipeline script"
	@echo "  validate           Validate integration wiring (any mode)"
	@echo "  validate-fallback  Require fallback mode wiring"
	@echo "  validate-real      Require real mode wiring"
	@echo "  run-fallback       Run API with explicit fallback-safe flags"
	@echo "  run-real           Run API preferring real integrations"
	@echo "  ci                 Local CI parity checks"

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

validate:
	python scripts/validate_integrations.py --expect any

validate-fallback:
	python scripts/validate_integrations.py --expect fallback

validate-real:
	python scripts/validate_integrations.py --expect real

run-fallback:
	ARN_USE_REAL_EMBEDDINGS=false ARN_USE_REAL_RERANK=false ARN_MEM0_ENABLED=false ARN_GRAPH_BACKEND=auto uvicorn services.api.main:app --host 0.0.0.0 --port 8000

run-real:
	ARN_USE_REAL_EMBEDDINGS=true ARN_USE_REAL_RERANK=true ARN_MEM0_ENABLED=true ARN_GRAPH_BACKEND=graphiti uvicorn services.api.main:app --host 0.0.0.0 --port 8000

ci:
	pytest -q
	python scripts/validate_integrations.py --expect fallback
