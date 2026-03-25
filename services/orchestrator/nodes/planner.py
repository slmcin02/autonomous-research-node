from services.orchestrator.state import RunState


def run(state: RunState, memory: dict, tracer=None) -> RunState:
    state.subqueries = [s.strip() for s in state.user_query.split("?") if s.strip()] or [state.user_query]
    state.planner_notes = f"Generated {len(state.subqueries)} subqueries; memory keys: {list(memory.keys())}"
    if tracer is not None:
        tracer.trace("planner:subqueries", {"run_id": state.run_id, "subquery_count": len(state.subqueries)})
    state.node_progress.append("planner")
    return state
