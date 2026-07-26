from app.patterns.context import PatternContext
from app.patterns.models import PatternMatch
from app.patterns.registry import PatternRegistry, build_pattern_registry


class PatternEngine:
    """Evaluates registered pattern detectors against a `PatternContext`.

    Deliberately thin and deliberately ignorant of strategies, decisions, or trade
    planning -- it doesn't know what a `Strategy` is, doesn't gate on confidence, and
    doesn't compute entry/stop/targets. It answers exactly one question: which
    registered patterns match this context, and why. Composing that answer into a
    decision is `DecisionEngine`/`TradePlanner`'s job, not this engine's.

    Defaults to the full initial pattern library (`build_pattern_registry()`) --
    pass an empty or custom `PatternRegistry` to run a subset instead.
    """

    def __init__(self, registry: PatternRegistry | None = None) -> None:
        self._registry = registry if registry is not None else build_pattern_registry()

    def evaluate(self, context: PatternContext) -> list[PatternMatch]:
        """Every `PatternMatch` that fires for `context`, across all registered detectors."""
        return self._registry.evaluate(context)
