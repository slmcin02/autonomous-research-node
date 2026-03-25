.PHONY: install dev test lint ingest smoke \
	validate-fallback validate-real validate-any validate-py314-audit diagnostics diagnostics-fallback diagnostics-mixed diagnostics-real \
	boot-fallback boot-mixed boot-real down-stack \
	smoke-fallback smoke-mixed smoke-real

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

validate-any:
	python scripts/validate_integrations.py --expect any

validate-fallback:
	python scripts/validate_integrations.py --expect fallback

validate-real:
	python scripts/validate_integrations.py --expect real

validate-py314-audit:
	python scripts/python314_audit.py --run-checks --output python314-audit.json

diagnostics:
	python scripts/runtime_stack.py diagnostics --mode fallback

diagnostics-fallback:
	python scripts/runtime_stack.py diagnostics --mode fallback

diagnostics-mixed:
	python scripts/runtime_stack.py diagnostics --mode mixed

diagnostics-real:
	python scripts/runtime_stack.py diagnostics --mode real

boot-fallback:
	python scripts/runtime_stack.py boot --mode fallback

boot-mixed:
	python scripts/runtime_stack.py boot --mode mixed

boot-real:
	python scripts/runtime_stack.py boot --mode real

down-stack:
	python scripts/runtime_stack.py down

smoke-fallback:
	python scripts/runtime_stack.py smoke --mode fallback

smoke-mixed:
	python scripts/runtime_stack.py smoke --mode mixed

smoke-real:
	python scripts/runtime_stack.py smoke --mode real
