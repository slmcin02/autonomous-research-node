from dataclasses import dataclass, field


@dataclass
class FormalRequest:
    statement: str
    assumptions: list[str] = field(default_factory=list)
