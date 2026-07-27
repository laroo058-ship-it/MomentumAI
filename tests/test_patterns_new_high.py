from datetime import datetime

from app.config.settings import PatternSettings
from app.patterns.context import PatternContext
from app.patterns.new_high import NewHighDetector
from tests.conftest import make_bar

NOW = datetime(2026, 7, 23, 10, 0)


def test_fires_when_latest_high_is_the_highest_in_the_window() -> None:
    detector = NewHighDetector(lookback=2)
    bars = [
        make_bar("2026-07-20", open=10, high=10, low=9, close=9.5, volume=1000),
        make_bar("2026-07-21", open=9.5, high=10.5, low=9.4, close=10.2, volume=1000),
    ]
    context = PatternContext(symbol="AAPL", bars=bars, timestamp=NOW)

    match = detector.detect(context)

    assert match is not None
    assert match.pattern_name == "new_high"


def test_silent_when_latest_high_is_not_the_highest() -> None:
    detector = NewHighDetector(lookback=3)
    bars = [
        make_bar("2026-07-20", open=10, high=12.0, low=9, close=11.0, volume=1000),
        make_bar("2026-07-21", open=11, high=11.5, low=10, close=11.0, volume=1000),
        make_bar("2026-07-22", open=11, high=11.2, low=10.5, close=11.0, volume=1000),
    ]
    context = PatternContext(symbol="AAPL", bars=bars, timestamp=NOW)

    assert detector.detect(context) is None


def test_silent_with_fewer_than_two_bars() -> None:
    detector = NewHighDetector()
    bars = [make_bar("2026-07-22", open=10, high=10, low=10, close=10, volume=1000)]
    context = PatternContext(symbol="AAPL", bars=bars, timestamp=NOW)

    assert detector.detect(context) is None


def test_silent_with_no_bars() -> None:
    detector = NewHighDetector()
    assert detector.detect(PatternContext(symbol="AAPL", timestamp=NOW)) is None


def test_from_settings_resolves_lookback() -> None:
    settings = PatternSettings(new_high_lookback=5)
    detector = NewHighDetector.from_settings(settings)
    assert detector._lookback == 5
