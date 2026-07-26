from datetime import datetime

from app.config.settings import PatternSettings
from app.patterns.context import PatternContext
from app.patterns.range_breakout import RangeBreakoutDetector
from tests.conftest import make_bar

NOW = datetime(2026, 7, 23, 10, 0)


def _bars_with_history_and_breakout(*, history_high: float, breakout_close: float) -> list:
    history = [
        make_bar(f"2026-07-{i:02d}", open=10, high=history_high, low=9.8, close=10.0, volume=1000)
        for i in range(1, 6)
    ]
    breakout = make_bar(
        "2026-07-06",
        open=history_high,
        high=breakout_close + 0.2,
        low=10.1,
        close=breakout_close,
        volume=2000,
    )
    return [*history, breakout]


def test_fires_when_close_breaks_above_the_range_high() -> None:
    detector = RangeBreakoutDetector(lookback=5)
    bars = _bars_with_history_and_breakout(history_high=10.2, breakout_close=11.3)
    context = PatternContext(symbol="AAPL", bars=bars, timestamp=NOW)

    match = detector.detect(context)

    assert match is not None
    assert match.pattern_name == "range_breakout"
    assert 0.0 < match.confidence <= 100.0


def test_silent_when_close_does_not_clear_the_range_high() -> None:
    detector = RangeBreakoutDetector(lookback=5)
    bars = _bars_with_history_and_breakout(history_high=10.2, breakout_close=10.0)
    context = PatternContext(symbol="AAPL", bars=bars, timestamp=NOW)

    assert detector.detect(context) is None


def test_silent_with_fewer_than_two_bars_in_the_window() -> None:
    detector = RangeBreakoutDetector(lookback=10)
    bars = [make_bar("2026-07-22", open=10, high=10, low=10, close=10, volume=1000)]
    context = PatternContext(symbol="AAPL", bars=bars, timestamp=NOW)

    assert detector.detect(context) is None


def test_from_settings_resolves_lookback() -> None:
    settings = PatternSettings(range_breakout_lookback=15)
    detector = RangeBreakoutDetector.from_settings(settings)
    assert detector._lookback == 15
