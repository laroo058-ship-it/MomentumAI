from datetime import datetime

from app.patterns.base import PatternDetector
from app.patterns.context import PatternContext
from app.patterns.engine import PatternEngine
from app.patterns.models import PatternMatch
from app.patterns.registry import PatternRegistry

NOW = datetime(2026, 7, 23, 10, 0)


class _AlwaysFiresDetector(PatternDetector):
    name = "always_fires"

    def detect(self, context: PatternContext) -> PatternMatch | None:
        return PatternMatch(
            symbol=context.symbol,
            pattern_name=self.name,
            confidence=100.0,
            timestamp=context.timestamp,
        )


def test_evaluate_delegates_to_the_registry() -> None:
    registry = PatternRegistry()
    registry.register(_AlwaysFiresDetector())
    engine = PatternEngine(registry)

    matches = engine.evaluate(PatternContext(symbol="AAPL", timestamp=NOW))

    assert [m.pattern_name for m in matches] == ["always_fires"]


def test_defaults_to_the_full_initial_pattern_library() -> None:
    engine = PatternEngine()
    matches = engine.evaluate(PatternContext(symbol="AAPL", timestamp=NOW))
    # No bars/indicators -- nothing should fire, but it shouldn't raise either.
    assert matches == []


def test_empty_registry_never_fires() -> None:
    engine = PatternEngine(PatternRegistry())
    matches = engine.evaluate(PatternContext(symbol="AAPL", timestamp=NOW))
    assert matches == []
