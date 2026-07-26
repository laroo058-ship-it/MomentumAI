from datetime import datetime

from app.config.settings import PatternSettings
from app.core.schemas.indicators import IndicatorSnapshot, OpeningRange
from app.patterns.context import PatternContext
from app.patterns.orb import OpeningRangeBreakoutDetector

NOW = datetime(2026, 7, 23, 10, 0)


def _indicators(*, opening_range: OpeningRange | None) -> IndicatorSnapshot:
    return IndicatorSnapshot(symbol="AAPL", opening_range=opening_range, timestamp=NOW)


def test_fires_when_price_clears_the_opening_range_high() -> None:
    detector = OpeningRangeBreakoutDetector(min_breakout_pct=0.0)
    context = PatternContext(
        symbol="AAPL",
        price=11.0,
        indicators=_indicators(opening_range=OpeningRange(high=10.0, low=9.5)),
        timestamp=NOW,
    )

    match = detector.detect(context)

    assert match is not None
    assert match.pattern_name == "opening_range_breakout"


def test_silent_when_price_below_opening_range_high() -> None:
    detector = OpeningRangeBreakoutDetector(min_breakout_pct=0.0)
    context = PatternContext(
        symbol="AAPL",
        price=9.9,
        indicators=_indicators(opening_range=OpeningRange(high=10.0, low=9.5)),
        timestamp=NOW,
    )
    assert detector.detect(context) is None


def test_silent_when_breakout_below_configured_margin() -> None:
    detector = OpeningRangeBreakoutDetector(min_breakout_pct=5.0)
    context = PatternContext(
        symbol="AAPL",
        price=10.1,
        indicators=_indicators(opening_range=OpeningRange(high=10.0, low=9.5)),
        timestamp=NOW,
    )
    assert detector.detect(context) is None


def test_silent_without_opening_range_data() -> None:
    detector = OpeningRangeBreakoutDetector()
    context = PatternContext(
        symbol="AAPL", price=11.0, indicators=_indicators(opening_range=None), timestamp=NOW
    )
    assert detector.detect(context) is None


def test_silent_without_indicators() -> None:
    detector = OpeningRangeBreakoutDetector()
    context = PatternContext(symbol="AAPL", price=11.0, indicators=None, timestamp=NOW)
    assert detector.detect(context) is None


def test_silent_without_price() -> None:
    detector = OpeningRangeBreakoutDetector()
    context = PatternContext(
        symbol="AAPL",
        price=None,
        indicators=_indicators(opening_range=OpeningRange(high=10.0, low=9.5)),
        timestamp=NOW,
    )
    assert detector.detect(context) is None


def test_from_settings_resolves_threshold() -> None:
    settings = PatternSettings(orb_min_breakout_pct=2.0)
    detector = OpeningRangeBreakoutDetector.from_settings(settings)
    assert detector._min_breakout_pct == 2.0
