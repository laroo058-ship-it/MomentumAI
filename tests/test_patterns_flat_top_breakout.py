from datetime import datetime

from app.config.settings import PatternSettings
from app.patterns.context import PatternContext
from app.patterns.flat_top_breakout import FlatTopBreakoutDetector
from tests.conftest import make_bar

NOW = datetime(2026, 7, 23, 10, 0)


def _flat_top_window(*, level: float, touches: int, lookback: int) -> list:
    bars = []
    for i in range(lookback):
        high = level if i < touches else level * 0.9
        bars.append(
            make_bar(
                f"2026-01-{i + 1:02d}",
                open=high * 0.98,
                high=high,
                low=high * 0.95,
                close=high * 0.97,
                volume=1000,
            )
        )
    # One extra "today" bar -- the detector's window excludes the very last bar,
    # treating context.price as the live/current price instead.
    bars.append(
        make_bar(
            f"2026-01-{lookback + 1:02d}",
            open=level,
            high=level,
            low=level,
            close=level,
            volume=1000,
        )
    )
    return bars


def test_fires_on_repeated_touches_and_a_breakout() -> None:
    detector = FlatTopBreakoutDetector(lookback=10, tolerance_pct=2.0, min_touches=2)
    bars = _flat_top_window(level=10.0, touches=3, lookback=10)
    context = PatternContext(symbol="AAPL", bars=bars, price=10.5, timestamp=NOW)

    match = detector.detect(context)

    assert match is not None
    assert match.pattern_name == "flat_top_breakout"


def test_silent_when_not_enough_touches() -> None:
    detector = FlatTopBreakoutDetector(lookback=10, tolerance_pct=2.0, min_touches=3)
    bars = _flat_top_window(level=10.0, touches=1, lookback=10)
    context = PatternContext(symbol="AAPL", bars=bars, price=10.5, timestamp=NOW)
    assert detector.detect(context) is None


def test_silent_when_price_has_not_broken_out() -> None:
    detector = FlatTopBreakoutDetector(lookback=10, tolerance_pct=2.0, min_touches=2)
    bars = _flat_top_window(level=10.0, touches=3, lookback=10)
    context = PatternContext(symbol="AAPL", bars=bars, price=9.5, timestamp=NOW)
    assert detector.detect(context) is None


def test_silent_with_insufficient_bars() -> None:
    detector = FlatTopBreakoutDetector(lookback=20)
    context = PatternContext(symbol="AAPL", bars=[], price=10.0, timestamp=NOW)
    assert detector.detect(context) is None


def test_from_settings_resolves_thresholds() -> None:
    settings = PatternSettings(flat_top_min_touches=3)
    detector = FlatTopBreakoutDetector.from_settings(settings)
    assert detector._min_touches == 3
