from dataclasses import dataclass


@dataclass
class ActionRequest:
    action_type: str
    command: str
