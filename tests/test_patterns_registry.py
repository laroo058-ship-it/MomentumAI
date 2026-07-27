from datetime import datetime

from app.patterns.base import PatternDetector
from app.patterns.context import PatternContext
from app.patterns.models import PatternMatch
from app.patterns.registry import PatternRegistry, build_pattern_registry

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


class _NeverFiresDetector(PatternDetector):
    name = "never_fires"

    def detect(self, context: PatternContext) -> PatternMatch | None:
        return None


def _context() -> PatternContext:
    return PatternContext(symbol="AAPL", timestamp=NOW)


def test_register_and_get() -> None:
    registry = PatternRegistry()
    detector = _AlwaysFiresDetector()
    registry.register(detector)

    assert registry.get("always_fires") is detector


def test_get_returns_none_for_unregistered_name() -> None:
    registry = PatternRegistry()
    assert registry.get("nope") is None


def test_register_replaces_existing_detector_with_same_name() -> None:
    registry = PatternRegistry()
    first = _AlwaysFiresDetector()
    second = _AlwaysFiresDetector()
    registry.register(first)
    registry.register(second)

    assert registry.get("always_fires") is second
    assert len(registry.all()) == 1


def test_unregister_removes_a_detector() -> None:
    registry = PatternRegistry()
    registry.register(_AlwaysFiresDetector())
    registry.unregister("always_fires")

    assert registry.get("always_fires") is None
    assert registry.all() == []


def test_unregister_unknown_name_is_a_no_op() -> None:
    registry = PatternRegistry()
    registry.unregister("nope")  # should not raise


def test_all_returns_every_registered_detector() -> None:
    registry = PatternRegistry()
    registry.register(_AlwaysFiresDetector())
    registry.register(_NeverFiresDetector())

    assert {d.name for d in registry.all()} == {"always_fires", "never_fires"}


def test_evaluate_collects_only_fired_matches() -> None:
    registry = PatternRegistry()
    registry.register(_AlwaysFiresDetector())
    registry.register(_NeverFiresDetector())

    matches = registry.evaluate(_context())

    assert [m.pattern_name for m in matches] == ["always_fires"]


def test_evaluate_returns_empty_list_with_no_detectors() -> None:
    registry = PatternRegistry()
    assert registry.evaluate(_context()) == []


def test_build_pattern_registry_registers_all_eleven_detectors() -> None:
    registry = build_pattern_registry()
    names = {d.name for d in registry.all()}
    assert names == {
        "new_high",
        "higher_highs_higher_lows",
        "range_breakout",
        "bull_flag",
        "opening_range_breakout",
        "vwap_bounce",
        "gap_and_go",
        "ema_pullback",
        "high_tight_flag",
        "flat_top_breakout",
        "abcd",
    }
