from datetime import datetime

from app.config.settings import PatternSettings
from app.patterns.context import PatternContext
from app.patterns.gap_go import GapAndGoDetector
from tests.conftest import make_bar

NOW = datetime(2026, 7, 23, 10, 0)


def _bars(*, previous_close: float, today_open: float) -> list:
    return [
        make_bar(
            "2026-01-01",
            open=previous_close,
            high=previous_close,
            low=previous_close,
            close=previous_close,
            volume=1000,
        ),
        make_bar(
            "2026-01-02",
            open=today_open,
            high=today_open,
            low=today_open,
            close=today_open,
            volume=1000,
        ),
    ]


def test_fires_on_a_large_gap_still_holding_above_open() -> None:
    detector = GapAndGoDetector(min_gap_pct=10.0)
    bars = _bars(previous_close=10.0, today_open=11.5)
    context = PatternContext(symbol="AAPL", bars=bars, price=11.6, timestamp=NOW)

    match = detector.detect(context)

    assert match is not None
    assert match.pattern_name == "gap_and_go"


def test_silent_when_gap_too_small() -> None:
    detector = GapAndGoDetector(min_gap_pct=10.0)
    bars = _bars(previous_close=10.0, today_open=10.5)
    context = PatternContext(symbol="AAPL", bars=bars, price=10.6, timestamp=NOW)
    assert detector.detect(context) is None


def test_silent_when_price_fades_below_open() -> None:
    detector = GapAndGoDetector(min_gap_pct=10.0)
    bars = _bars(previous_close=10.0, today_open=11.5)
    context = PatternContext(symbol="AAPL", bars=bars, price=11.0, timestamp=NOW)
    assert detector.detect(context) is None


def test_silent_with_fewer_than_two_bars() -> None:
    detector = GapAndGoDetector()
    context = PatternContext(symbol="AAPL", bars=[], price=11.0, timestamp=NOW)
    assert detector.detect(context) is None


def test_silent_without_price() -> None:
    detector = GapAndGoDetector()
    bars = _bars(previous_close=10.0, today_open=11.5)
    context = PatternContext(symbol="AAPL", bars=bars, price=None, timestamp=NOW)
    assert detector.detect(context) is None


def test_from_settings_resolves_threshold() -> None:
    settings = PatternSettings(gap_and_go_min_gap_pct=5.0)
    detector = GapAndGoDetector.from_settings(settings)
    assert detector._min_gap_pct == 5.0
