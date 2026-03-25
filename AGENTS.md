# AGENTS.md

## Scope
These instructions apply to the entire repository.

## Architecture guardrails
- Preserve separated planes:
  - retrieval plane (`services/retrieval`, LanceDB-backed)
  - analytics plane (`services/storage/duck.py`, DuckDB-backed)
  - graph plane (`services/storage/graphiti_client.py`, Falkor/Graphiti/fallback)
  - memory plane (`services/storage/mem0_client.py`, Mem0/fallback)
- Do not collapse plane responsibilities into a single storage abstraction.
- Keep fallback mode operational with no optional extras installed.

## Config and docs consistency
When introducing or changing environment flags, update all of:
- `services/config.py`
- `.env.example`
- `README.md` runtime flag section
- validation/tests that assert mode wiring

## CI and validation expectations
- Keep `make test`, `make validate-fallback`, and `make ci` green in default dev environments.
- Real-mode validation should remain explicit and opt-in (`make validate-real`).

## Makefile conventions
- Keep high-level targets discoverable via `make help`.
- Add new automation as targets instead of long ad-hoc shell snippets in docs.
