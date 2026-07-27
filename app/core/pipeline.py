from abc import ABC, abstractmethod
from typing import Any

from app.core.logger import logger


class Stage[TIn, TOut](ABC):
    """A single step in a `Pipeline`: consumes a list of `TIn`, produces a list of `TOut`.

    Each stage is free to filter (return fewer items), enrich (return the same items with
    more fields populated), or transform (return a different type entirely) — that's what
    lets heterogeneous stages like a `PriceFilter` (`ScanCandidate` -> `ScanCandidate`) and a
    `TradePlannerStage` (`ScanCandidate` -> `Trade`) plug into the same engine.
    """

    name: str

    @abstractmethod
    def apply(self, items: list[TIn]) -> list[TOut]:
        """Process `items`, returning what survives this stage (and/or what it produces)."""


class Pipeline:
    """Runs an ordered chain of stages, feeding each stage's output into the next.

    Individual stages are typed (`Stage[TIn, TOut]`), but the chain as a whole isn't
    statically checked end-to-end here: wiring two stages together whose types don't
    line up is a runtime bug, not a type error. Keep stage order and adjacent
    in/out types in sync by hand when composing a `Pipeline`.
    """

    def __init__(self, stages: list[Stage[Any, Any]]) -> None:
        self._stages = stages

    def run(self, initial: list[Any]) -> list[Any]:
        """Thread `initial` through every stage in order, stopping early if one empties the list."""
        items = initial
        for stage in self._stages:
            items = stage.apply(items)
            logger.debug("{}: {} item(s) remain", stage.name, len(items))
            if not items:
                break
        return items
