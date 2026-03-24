from __future__ import annotations

import json
from dataclasses import asdict, field, is_dataclass
from typing import Any


class ModelMixin:
    def model_dump(self) -> dict[str, Any]:
        if is_dataclass(self):
            return asdict(self)
        return dict(self.__dict__)

    def model_dump_json(self) -> str:
        return json.dumps(self.model_dump())


def list_field():
    return field(default_factory=list)


def dict_field():
    return field(default_factory=dict)
