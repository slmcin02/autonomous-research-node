from services.orchestrator.state import HypothesisRecord, RunState
from services.storage.provenance import stable_id


def run(state: RunState, memory: dict, tracer=None) -> RunState:
    state.subqueries = [s.strip() for s in state.user_query.split("?") if s.strip()] or [state.user_query]
    state.planner_notes = f"Generated {len(state.subqueries)} subqueries; memory keys: {list(memory.keys())}"
    hypothesis_count = 3
    base_query = state.user_query.strip()
    variants = [
        ("primary", base_query),
        ("mechanism", f"{base_query} through mediating mechanisms"),
        ("alternative", f"{base_query} under alternative contextual assumptions"),
    ]
    state.hypotheses = [
        HypothesisRecord(
            hypothesis_id=stable_id("hyp", f"{state.run_id}:{label}:{statement}"),
            statement=statement,
            rationale=f"Hypothesis generated from {label} framing of the user query.",
            status="candidate",
            support_score=0.0,
            confidence=0.0,
            contradiction_flag=False,
            coverage_gap="not_assessed",
        ).model_dump()
        for label, statement in variants[:hypothesis_count]
    ]

    reused = state.reused_prior_run_items or {}
    for seed in reused.get("seed_hypotheses", [])[:2]:
        statement = (seed.get("statement") or "").strip()
        if not statement:
            continue
        state.hypotheses.append(
            {
                **HypothesisRecord(
                    hypothesis_id=stable_id("hyp", f"{state.run_id}:prior:{seed.get('source_run_id')}:{statement}"),
                    statement=statement,
                    rationale="Bootstrapped from prior-run cross-run memory snapshot.",
                    status="candidate",
                    support_score=0.0,
                    confidence=0.0,
                    contradiction_flag=False,
                    coverage_gap="not_assessed",
                ).model_dump(),
                "reuse_provenance": {
                    "source_run_id": seed.get("source_run_id"),
                    "source_hypothesis_id": seed.get("hypothesis_id"),
                    "reuse_type": seed.get("reuse_type"),
                    "previously_weak_or_rejected": bool(seed.get("previously_weak_or_rejected", False)),
                },
            }
        )

    if reused.get("watchlist_unresolved_claims"):
        state.planner_notes += f"; carryover_watchlist={len(reused.get('watchlist_unresolved_claims', []))}"
    if tracer is not None:
        tracer.trace(
            "planner:subqueries",
            {
                "run_id": state.run_id,
                "subquery_count": len(state.subqueries),
                "hypothesis_count": len(state.hypotheses),
            },
        )
    state.node_progress.append("planner")
    return state
