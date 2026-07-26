from abc import ABC, abstractmethod

from app.patterns.context import PatternContext
from app.patterns.models import PatternMatch


class PatternDetector(ABC):
    """One independently testable chart-pattern detector -- the plugin unit
    `PatternRegistry` registers and `PatternEngine` evaluates.

    Detectors are deliberately narrow: given a `PatternContext`, decide whether this one
    pattern fires, and if so, explain why. A detector never sees other detectors, never
    knows about strategies or trade planning, and never calls a provider itself --
    everything it needs arrives pre-computed on `context`.
    """

    name: str

    @abstractmethod
    def detect(self, context: PatternContext) -> PatternMatch | None:
        """Return a `PatternMatch` if this pattern fires for `context`, else `None`."""
