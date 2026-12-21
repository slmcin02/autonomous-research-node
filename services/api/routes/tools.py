from services.exec.action_schema import ActionRequest


def execute_tool(req: ActionRequest) -> dict:
    # Arbitrary caller-controlled shell commands are not an admitted tool.
    # Authenticated owners must use a separately authorized execution path.
    return {"status": "blocked", "reason": "remote shell dispatch disabled"}
