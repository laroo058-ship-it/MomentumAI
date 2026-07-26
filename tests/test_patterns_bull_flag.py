from datetime import datetime

from app.config.settings import PatternSettings
from app.patterns.bull_flag import BullFlagDetector
from app.patterns.context import PatternContext
from tests.conftest import make_bar

NOW = datetime(2026, 7, 23, 10, 0)


def _bars_with_pole_and_flag(*, pole_gain_pct: float, flag_range_pct: float) -> list:
    pole_start = 10.0
    pole_end = pole_start * (1 + pole_gain_pct / 100)
    pole = []
    for i in range(5):
        close = pole_start + (pole_end - pole_start) * (i / 4)
        pole.append(
            make_bar(
                f"2026-01-{i + 1:02d}", open=close, high=close, low=close, close=close, volume=1000
            )
        )
    flag_high = pole_end * (1 + flag_range_pct / 200)
    flag_low = pole_end * (1 - flag_range_pct / 200)
    flag = [
        make_bar(
            f"2026-01-{i + 6:02d}",
            open=pole_end,
            high=flag_high,
            low=flag_low,
            close=pole_end,
            volume=1000,
        )
        for i in range(3)
    ]
    return pole + flag


def test_fires_on_a_qualifying_pole_and_flag() -> None:
    detector = BullFlagDetector(min_pole_gain_pct=15.0, max_flag_range_pct=5.0)
    bars = _bars_with_pole_and_flag(pole_gain_pct=20.0, flag_range_pct=2.0)
    context = PatternContext(symbol="AAPL", bars=bars, timestamp=NOW)

    match = detector.detect(context)

    assert match is not None
    assert match.pattern_name == "bull_flag"
    assert match.symbol == "AAPL"
    assert 0.0 < match.confidence <= 100.0
    assert match.reasons


def test_silent_when_pole_gain_too_small() -> None:
    detector = BullFlagDetector(min_pole_gain_pct=15.0, max_flag_range_pct=5.0)
    bars = _bars_with_pole_and_flag(pole_gain_pct=5.0, flag_range_pct=2.0)
    context = PatternContext(symbol="AAPL", bars=bars, timestamp=NOW)

    assert detector.detect(context) is None


def test_silent_when_flag_range_too_wide() -> None:
    detector = BullFlagDetector(min_pole_gain_pct=15.0, max_flag_range_pct=5.0)
    bars = _bars_with_pole_and_flag(pole_gain_pct=20.0, flag_range_pct=20.0)
    context = PatternContext(symbol="AAPL", bars=bars, timestamp=NOW)

    assert detector.detect(context) is None


def test_silent_with_insufficient_bars() -> None:
    detector = BullFlagDetector()
    context = PatternContext(symbol="AAPL", bars=[], timestamp=NOW)
    assert detector.detect(context) is None


def test_from_settings_resolves_thresholds() -> None:
    settings = PatternSettings(bull_flag_min_pole_gain_pct=10.0)
    detector = BullFlagDetector.from_settings(settings)
    assert detector._min_pole_gain_pct == 10.0
