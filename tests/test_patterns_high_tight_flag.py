from datetime import datetime

from app.config.settings import PatternSettings
from app.patterns.context import PatternContext
from app.patterns.high_tight_flag import HighTightFlagDetector
from tests.conftest import make_bar

NOW = datetime(2026, 7, 23, 10, 0)


def _bars(*, pole_bars: int, flag_bars: int, pole_gain_pct: float, flag_range_pct: float) -> list:
    pole_start = 10.0
    pole_end = pole_start * (1 + pole_gain_pct / 100)
    pole = []
    for i in range(pole_bars):
        close = pole_start + (pole_end - pole_start) * (i / (pole_bars - 1))
        pole.append(
            make_bar(
                f"2026-{(i // 28) + 1:02d}-{(i % 28) + 1:02d}",
                open=close,
                high=close,
                low=close,
                close=close,
                volume=1000,
            )
        )
    flag_high = pole_end * (1 + flag_range_pct / 200)
    flag_low = pole_end * (1 - flag_range_pct / 200)
    flag = [
        make_bar(
            f"2026-{((pole_bars + i) // 28) + 1:02d}-{((pole_bars + i) % 28) + 1:02d}",
            open=pole_end,
            high=flag_high,
            low=flag_low,
            close=pole_end,
            volume=1000,
        )
        for i in range(flag_bars)
    ]
    return pole + flag


def test_fires_on_an_extreme_pole_and_loose_flag() -> None:
    detector = HighTightFlagDetector(
        pole_bars=20, flag_bars=10, min_pole_gain_pct=100.0, max_flag_range_pct=25.0
    )
    bars = _bars(pole_bars=20, flag_bars=10, pole_gain_pct=150.0, flag_range_pct=10.0)
    context = PatternContext(symbol="AAPL", bars=bars, timestamp=NOW)

    match = detector.detect(context)

    assert match is not None
    assert match.pattern_name == "high_tight_flag"


def test_silent_when_pole_gain_below_extreme_threshold() -> None:
    detector = HighTightFlagDetector(
        pole_bars=20, flag_bars=10, min_pole_gain_pct=100.0, max_flag_range_pct=25.0
    )
    bars = _bars(pole_bars=20, flag_bars=10, pole_gain_pct=30.0, flag_range_pct=10.0)
    context = PatternContext(symbol="AAPL", bars=bars, timestamp=NOW)
    assert detector.detect(context) is None


def test_silent_when_flag_range_too_wide() -> None:
    detector = HighTightFlagDetector(
        pole_bars=20, flag_bars=10, min_pole_gain_pct=100.0, max_flag_range_pct=25.0
    )
    bars = _bars(pole_bars=20, flag_bars=10, pole_gain_pct=150.0, flag_range_pct=50.0)
    context = PatternContext(symbol="AAPL", bars=bars, timestamp=NOW)
    assert detector.detect(context) is None


def test_silent_with_insufficient_bars() -> None:
    detector = HighTightFlagDetector()
    context = PatternContext(symbol="AAPL", bars=[], timestamp=NOW)
    assert detector.detect(context) is None


def test_from_settings_resolves_thresholds() -> None:
    settings = PatternSettings(high_tight_flag_min_pole_gain_pct=80.0)
    detector = HighTightFlagDetector.from_settings(settings)
    assert detector._min_pole_gain_pct == 80.0
