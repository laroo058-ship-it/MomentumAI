from datetime import datetime

from app.config.settings import PatternSettings
from app.patterns.context import PatternContext
from app.patterns.higher_highs_higher_lows import HigherHighsHigherLowsDetector
from tests.conftest import make_bar

NOW = datetime(2026, 7, 23, 10, 0)


def test_fires_on_three_consecutive_higher_highs_and_higher_lows() -> None:
    detector = HigherHighsHigherLowsDetector(window=3)
    bars = [
        make_bar("2026-07-20", open=10, high=10, low=9, close=9.8, volume=1000),
        make_bar("2026-07-21", open=9.9, high=11, low=9.5, close=10.8, volume=1000),
        make_bar("2026-07-22", open=10.9, high=12, low=10, close=11.8, volume=1000),
    ]
    context = PatternContext(symbol="AAPL", bars=bars, timestamp=NOW)

    match = detector.detect(context)

    assert match is not None
    assert match.pattern_name == "higher_highs_higher_lows"


def test_silent_on_a_flat_series() -> None:
    detector = HigherHighsHigherLowsDetector(window=3)
    bars = [
        make_bar("2026-07-20", open=10, high=10.1, low=9.9, close=10.0, volume=1000),
        make_bar("2026-07-21", open=10.0, high=10.1, low=9.9, close=10.0, volume=1000),
        make_bar("2026-07-22", open=10.0, high=10.1, low=9.9, close=10.0, volume=1000),
    ]
    context = PatternContext(symbol="AAPL", bars=bars, timestamp=NOW)

    assert detector.detect(context) is None


def test_silent_when_highs_rise_but_lows_dont() -> None:
    detector = HigherHighsHigherLowsDetector(window=3)
    bars = [
        make_bar("2026-07-20", open=10, high=10, low=9.5, volume=1000, close=9.8),
        make_bar("2026-07-21", open=9.9, high=11, low=9.0, volume=1000, close=10.8),
        make_bar("2026-07-22", open=10.9, high=12, low=8.5, volume=1000, close=11.8),
    ]
    context = PatternContext(symbol="AAPL", bars=bars, timestamp=NOW)

    assert detector.detect(context) is None


def test_silent_with_fewer_bars_than_the_window() -> None:
    detector = HigherHighsHigherLowsDetector(window=3)
    bars = [
        make_bar("2026-07-20", open=10, high=10, low=9, close=9.8, volume=1000),
        make_bar("2026-07-21", open=9.9, high=11, low=9.5, close=10.8, volume=1000),
    ]
    context = PatternContext(symbol="AAPL", bars=bars, timestamp=NOW)

    assert detector.detect(context) is None


def test_from_settings_resolves_window() -> None:
    settings = PatternSettings(higher_highs_higher_lows_window=5)
    detector = HigherHighsHigherLowsDetector.from_settings(settings)
    assert detector._window == 5
