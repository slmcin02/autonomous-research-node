from services.exec.action_schema import ActionRequest


def requires_human_gate(action: ActionRequest) -> bool:
    high_risk = {"delete_outside_workspace", "broker_action", "credential_change", "os_mutation"}
    return action.action_type in high_risk
