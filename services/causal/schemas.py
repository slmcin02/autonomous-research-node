from dataclasses import dataclass


@dataclass
class CausalRequest:
    dataset_locator: str
    treatment: str
    outcome: str
