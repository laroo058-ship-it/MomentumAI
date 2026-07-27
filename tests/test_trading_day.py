from datetime import datetime

import pytest

from app.core.schemas.session import MarketSession
from app.core.trading_day import TradingDayEngine


@pytest.fixture
def engine() -> TradingDayEngine:
    return TradingDayEngine()


@pytest.mark.parametrize(
    ("hour", "minute", "expected"),
    [
        (4, 0, MarketSession.EARLY_PREMARKET),
        (6, 59, MarketSession.EARLY_PREMARKET),
        (7, 0, MarketSession.MAIN_PREMARKET),
        (9, 29, MarketSession.MAIN_PREMARKET),
        (9, 30, MarketSession.OPENING_DRIVE),
        (9, 59, MarketSession.OPENING_DRIVE),
        (10, 0, MarketSession.MOMENTUM_WINDOW),
        (10, 59, MarketSession.MOMENTUM_WINDOW),
        (11, 0, MarketSession.LUNCH),
        (12, 59, MarketSession.LUNCH),
        (13, 0, MarketSession.AFTERNOON),
        (15, 29, MarketSession.AFTERNOON),
        (15, 30, MarketSession.POWER_HOUR),
        (15, 59, MarketSession.POWER_HOUR),
        (16, 0, MarketSession.CLOSED),
        (3, 59, MarketSession.CLOSED),
        (0, 0, MarketSession.CLOSED),
    ],
)
def test_resolves_weekday_session_boundaries(engine, hour, minute, expected) -> None:
    # 2026-07-23 is a Thursday
    moment = datetime(2026, 7, 23, hour, minute)
    assert engine.get_session(moment) == expected


def test_weekend_is_always_closed(engine) -> None:
    saturday = datetime(2026, 7, 25, 10, 0)
    sunday = datetime(2026, 7, 26, 10, 0)

    assert engine.get_session(saturday) == MarketSession.CLOSED
    assert engine.get_session(sunday) == MarketSession.CLOSED


def test_get_session_defaults_to_now(engine) -> None:
    assert engine.get_session() in set(MarketSession)


def test_timezone_aware_datetime_is_converted_to_eastern(engine) -> None:
    from zoneinfo import ZoneInfo

    # 14:30 UTC = 10:30 Eastern during daylight time -> Momentum Window
    utc_moment = datetime(2026, 7, 23, 14, 30, tzinfo=ZoneInfo("UTC"))
    assert engine.get_session(utc_moment) == MarketSession.MOMENTUM_WINDOW
