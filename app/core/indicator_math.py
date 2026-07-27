from datetime import datetime, time

from app.core.schemas.market_data import IntradayBar, PriceBar
from app.core.trading_day import EASTERN

SESSION_OPEN = time(9, 30)


def eastern_time(timestamp: datetime) -> time:
    """Convert a timestamp to its US/Eastern wall-clock time.

    A naive `timestamp` is assumed to already represent US/Eastern time, matching
    `TradingDayEngine`'s convention.
    """
    if timestamp.tzinfo is not None:
        timestamp = timestamp.astimezone(EASTERN)
    return timestamp.time()


def compute_vwap(intraday_bars: list[IntradayBar]) -> float | None:
    """Cumulative typical-price x volume / volume, from 9:30 ET onward.

    `None` if there are no regular-session bars (e.g. still premarket, or no data).
    """
    session_bars = [bar for bar in intraday_bars if eastern_time(bar.timestamp) >= SESSION_OPEN]
    total_volume = sum(bar.volume for bar in session_bars)
    if total_volume == 0:
        return None
    typical_price_volume = sum(
        ((bar.high + bar.low + bar.close) / 3) * bar.volume for bar in session_bars
    )
    return typical_price_volume / total_volume


def compute_premarket_high(intraday_bars: list[IntradayBar]) -> float | None:
    """The highest high among bars before 9:30 ET. `None` if there are none."""
    premarket_bars = [bar for bar in intraday_bars if eastern_time(bar.timestamp) < SESSION_OPEN]
    if not premarket_bars:
        return None
    return max(bar.high for bar in premarket_bars)


def compute_rvol(bars: list[PriceBar], *, lookback_days: int = 20) -> float | None:
    """Today's volume divided by the average volume over the trailing `lookback_days`.

    `None` if there isn't at least one prior day of history to compare against.
    """
    window = bars[-(lookback_days + 1) :]
    if len(window) < 2:
        return None
    *history, today = window
    average_volume = sum(bar.volume for bar in history) / len(history)
    if average_volume == 0:
        return None
    return today.volume / average_volume
