# Earth Truth Engine V13.7 Integration

This repository should absorb the Earth Validation Lab V13.7 Truth Engine pack as a dedicated local-first research lane.

## What V13.7 adds

- Source discovery registry for OpenAlex, Semantic Scholar, Crossref, arXiv, NASA/NTRS/data.nasa.gov, NOAA/SWPC, USGS, INTERMAGNET, SuperMAG, Natural Earth, and local sensor files.
- Bayesian hypothesis lifecycle engine with claim statuses: candidate, testable, mixed, supported, weakened, falsified, retired.
- Bounded combinatorial discovery for site chains and frequency/site/theory tests.
- Provenance graph output for theory -> claim -> evidence -> source lineage.
- Adversarial validation checks for selection bias, look-elsewhere effects, clustered geography, instrument artifacts, source quality, dimensional errors, and postdiction.
- Local fallback truth-cycle demo that does not need external APIs.

## Integration target

Port these modules from the V13.7 ZIP into the repo service layer:

- `src/earth_v13/research_sources.py`
- `src/earth_v13/hypothesis_engine.py`
- `src/earth_v13/combinatorial_discovery.py`
- `src/earth_v13/provenance_graph.py`
- `src/earth_v13/adversarial_validation.py`
- `src/earth_v13/autonomous_loop.py`
- `src/earth_v13/source_discovery.py`

## Make targets to add

```bash
make earth-truth-cycle
make inspect-earth-truth-cycle
make validate-earth-truth-artifacts
```

## Quality gates

- Full fallback run must pass without external services.
- No real API calls in CI; use fixtures.
- No promotion of global-grid, portal, CHSH, CMB/GW boost, exact harmonic, or 2036 activation claims unless hard gates are satisfied.
- Spatial claims require HEALPix/nulls and sealed/prospective prediction.
- Sensor claims require station provenance, raw/processed audit, and independent replication.
- Every run artifact must include run ID, schema version, source IDs, and provenance.

## Codex direction

Use `docs/CODEX_PROMPT_EARTH_V13_7_TRUTH_ENGINE.md` from the V13.7 ZIP as the exact implementation prompt. Keep Python 3.13 primary and preserve the existing local-first planes described in this repo.
