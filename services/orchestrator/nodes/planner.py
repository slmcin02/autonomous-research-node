from services.orchestrator.state import RunState


def run(state: RunState, memory: dict) -> RunState:
    state.subqueries = [s.strip() for s in state.user_query.split("?") if s.strip()] or [state.user_query]
    state.planner_notes = f"Generated {len(state.subqueries)} subqueries; memory keys: {list(memory.keys())}"
    state.node_progress.append("planner")
    return state
