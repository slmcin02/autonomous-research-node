from services.exec.action_schema import ActionRequest
from services.exec.docker_runner import run_bounded
from services.orchestrator.policies.human_gate import requires_human_gate


def execute_tool(req: ActionRequest) -> dict:
    if requires_human_gate(req):
        return {"status": "blocked", "reason": "human review required"}
    return {"status": "executed", "result": run_bounded(req.command)}
