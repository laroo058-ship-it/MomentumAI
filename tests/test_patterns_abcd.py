from datetime import datetime

from app.config.settings import PatternSettings
from app.patterns.abcd import AbcdDetector
from app.patterns.context import PatternContext
from tests.conftest import make_bar

NOW = datetime(2026, 7, 23, 10, 0)


def _flat_segment(day_start: int, count: int, *, low: float, high: float) -> list:
    return [
        make_bar(
            f"2026-01-{day_start + i:02d}",
            open=low,
            high=high,
            low=low,
            close=(low + high) / 2,
            volume=1000,
        )
        for i in range(count)
    ]


def test_fires_on_a_qualifying_abcd_structure() -> None:
    detector = AbcdDetector(
        swing_window=3,
        min_retracement_pct=38.2,
        max_retracement_pct=78.6,
        projection_tolerance_pct=15.0,
    )
    # A = 10 (low of first segment), B = 20 (high of second segment) -> AB = 10.
    # C = 20 - 5 = 15 (50% retracement, inside the 38.2-78.6 zone).
    # D (context.price) = 15 + 10 = 25 (a 1:1 CD=AB projection).
    bars = (
        _flat_segment(1, 3, low=10.0, high=10.0)
        + _flat_segment(4, 3, low=20.0, high=20.0)
        + _flat_segment(7, 3, low=15.0, high=15.0)
    )
    context = PatternContext(symbol="AAPL", bars=bars, price=25.0, timestamp=NOW)

    match = detector.detect(context)

    assert match is not None
    assert match.pattern_name == "abcd"


def test_silent_when_retracement_outside_the_configured_zone() -> None:
    detector = AbcdDetector(swing_window=3, min_retracement_pct=38.2, max_retracement_pct=78.6)
    # C = 19 -> only a 10% retracement of the 10-wide AB leg -- too shallow.
    bars = (
        _flat_segment(1, 3, low=10.0, high=10.0)
        + _flat_segment(4, 3, low=20.0, high=20.0)
        + _flat_segment(7, 3, low=19.0, high=19.0)
    )
    context = PatternContext(symbol="AAPL", bars=bars, price=29.0, timestamp=NOW)
    assert detector.detect(context) is None


def test_silent_when_projection_outside_tolerance() -> None:
    detector = AbcdDetector(swing_window=3, projection_tolerance_pct=15.0)
    bars = (
        _flat_segment(1, 3, low=10.0, high=10.0)
        + _flat_segment(4, 3, low=20.0, high=20.0)
        + _flat_segment(7, 3, low=15.0, high=15.0)
    )
    # CD = 5, AB = 10 -- a 50% projection error, well outside 15% tolerance.
    context = PatternContext(symbol="AAPL", bars=bars, price=20.0, timestamp=NOW)
    assert detector.detect(context) is None


def test_silent_with_insufficient_bars() -> None:
    detector = AbcdDetector(swing_window=10)
    context = PatternContext(symbol="AAPL", bars=[], price=25.0, timestamp=NOW)
    assert detector.detect(context) is None


def test_silent_without_price() -> None:
    detector = AbcdDetector(swing_window=3)
    bars = (
        _flat_segment(1, 3, low=10.0, high=10.0)
        + _flat_segment(4, 3, low=20.0, high=20.0)
        + _flat_segment(7, 3, low=15.0, high=15.0)
    )
    context = PatternContext(symbol="AAPL", bars=bars, price=None, timestamp=NOW)
    assert detector.detect(context) is None


def test_from_settings_resolves_thresholds() -> None:
    settings = PatternSettings(abcd_swing_window=5)
    detector = AbcdDetector.from_settings(settings)
    assert detector._swing_window == 5
