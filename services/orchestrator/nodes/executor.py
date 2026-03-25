from services.orchestrator.state import RunState
from services.exec.docker_runner import run_bounded


def run(state: RunState, tracer=None) -> RunState:
    result = run_bounded("echo bounded_executor_ok")
    state.execution_notes = str(result)
    if tracer is not None:
        tracer.trace(
            "tool:run_bounded",
            {"run_id": state.run_id, "returncode": result.get("returncode", -1), "stderr_len": len(result.get("stderr", ""))},
        )
    state.node_progress.append("executor")
    return state
