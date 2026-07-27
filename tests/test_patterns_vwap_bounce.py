from datetime import datetime

from app.config.settings import PatternSettings
from app.core.schemas.indicators import IndicatorSnapshot
from app.patterns.context import PatternContext
from app.patterns.vwap_bounce import VwapBounceDetector
from tests.conftest import make_intraday_bar

NOW = datetime(2026, 7, 23, 10, 0)


def _indicators(*, vwap: float | None) -> IndicatorSnapshot:
    return IndicatorSnapshot(symbol="AAPL", vwap=vwap, timestamp=NOW)


def test_fires_on_a_dip_to_vwap_and_reclaim() -> None:
    detector = VwapBounceDetector(max_distance_pct=1.0)
    intraday = [
        make_intraday_bar(
            "2026-01-01T09:30", open=10.2, high=10.3, low=9.95, close=10.0, volume=100
        ),
        make_intraday_bar(
            "2026-01-01T09:31", open=10.0, high=10.2, low=10.0, close=10.15, volume=100
        ),
    ]
    context = PatternContext(
        symbol="AAPL",
        price=10.3,
        intraday_bars=intraday,
        indicators=_indicators(vwap=10.0),
        timestamp=NOW,
    )

    match = detector.detect(context)

    assert match is not None
    assert match.pattern_name == "vwap_bounce"


def test_silent_when_price_not_above_vwap() -> None:
    detector = VwapBounceDetector(max_distance_pct=1.0)
    intraday = [
        make_intraday_bar("2026-01-01T09:30", open=10.0, high=10.1, low=9.9, close=9.95, volume=100)
    ]
    context = PatternContext(
        symbol="AAPL",
        price=9.95,
        intraday_bars=intraday,
        indicators=_indicators(vwap=10.0),
        timestamp=NOW,
    )
    assert detector.detect(context) is None


def test_silent_when_no_bar_dipped_near_vwap() -> None:
    detector = VwapBounceDetector(max_distance_pct=1.0)
    intraday = [
        make_intraday_bar(
            "2026-01-01T09:30", open=10.5, high=10.6, low=10.4, close=10.5, volume=100
        )
    ]
    context = PatternContext(
        symbol="AAPL",
        price=10.6,
        intraday_bars=intraday,
        indicators=_indicators(vwap=10.0),
        timestamp=NOW,
    )
    assert detector.detect(context) is None


def test_silent_without_intraday_bars() -> None:
    detector = VwapBounceDetector()
    context = PatternContext(
        symbol="AAPL",
        price=10.3,
        intraday_bars=[],
        indicators=_indicators(vwap=10.0),
        timestamp=NOW,
    )
    assert detector.detect(context) is None


def test_silent_without_vwap() -> None:
    detector = VwapBounceDetector()
    intraday = [
        make_intraday_bar("2026-01-01T09:30", open=10.0, high=10.1, low=9.9, close=10.0, volume=100)
    ]
    context = PatternContext(
        symbol="AAPL",
        price=10.3,
        intraday_bars=intraday,
        indicators=_indicators(vwap=None),
        timestamp=NOW,
    )
    assert detector.detect(context) is None


def test_from_settings_resolves_threshold() -> None:
    settings = PatternSettings(vwap_bounce_max_distance_pct=2.0)
    detector = VwapBounceDetector.from_settings(settings)
    assert detector._max_distance_pct == 2.0
