from services.orchestrator.state import RunState
from services.exec.docker_runner import run_bounded


def run(state: RunState) -> RunState:
    result = run_bounded("echo bounded_executor_ok")
    state.execution_notes = str(result)
    state.node_progress.append("executor")
    return state
