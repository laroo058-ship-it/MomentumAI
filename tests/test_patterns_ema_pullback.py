from datetime import datetime

from app.config.settings import PatternSettings
from app.core.schemas.indicators import IndicatorSnapshot
from app.patterns.context import PatternContext
from app.patterns.ema_pullback import EmaPullbackDetector

NOW = datetime(2026, 7, 23, 10, 0)


def _indicators(*, ema9: float | None, ema20: float | None) -> IndicatorSnapshot:
    return IndicatorSnapshot(symbol="AAPL", ema9=ema9, ema20=ema20, timestamp=NOW)


def test_fires_when_uptrend_and_price_near_ema9() -> None:
    detector = EmaPullbackDetector(max_distance_pct=2.0)
    context = PatternContext(
        symbol="AAPL", price=10.1, indicators=_indicators(ema9=10.0, ema20=9.5), timestamp=NOW
    )

    match = detector.detect(context)

    assert match is not None
    assert match.pattern_name == "ema_pullback"


def test_silent_when_not_an_uptrend() -> None:
    detector = EmaPullbackDetector(max_distance_pct=2.0)
    context = PatternContext(
        symbol="AAPL", price=9.4, indicators=_indicators(ema9=9.5, ema20=10.0), timestamp=NOW
    )
    assert detector.detect(context) is None


def test_silent_when_price_too_far_from_ema9() -> None:
    detector = EmaPullbackDetector(max_distance_pct=2.0)
    context = PatternContext(
        symbol="AAPL", price=11.0, indicators=_indicators(ema9=10.0, ema20=9.5), timestamp=NOW
    )
    assert detector.detect(context) is None


def test_silent_without_ema_data() -> None:
    detector = EmaPullbackDetector()
    context = PatternContext(
        symbol="AAPL", price=10.1, indicators=_indicators(ema9=None, ema20=None), timestamp=NOW
    )
    assert detector.detect(context) is None


def test_from_settings_resolves_threshold() -> None:
    settings = PatternSettings(ema_pullback_max_distance_pct=3.0)
    detector = EmaPullbackDetector.from_settings(settings)
    assert detector._max_distance_pct == 3.0
