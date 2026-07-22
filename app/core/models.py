from dataclasses import dataclass
from typing import Any, Dict


@dataclass
class RegimeData:
    name: str
    parameters: Dict[str, Any]


@dataclass
class ModelOutput:
    success: bool
    payload: Dict[str, Any]
