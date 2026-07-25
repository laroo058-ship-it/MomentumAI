from datetime import time

from app.core.indicator_math import SESSION_OPEN, eastern_time
from app.core.schemas.indicators import OpeningRange
from app.core.schemas.market_data import IntradayBar


def compute_opening_range(
    intraday_bars: list[IntradayBar], *, minutes: int = 5
) -> OpeningRange | None:
    """The high/low of the first `minutes` of the regular session (from 9:30 ET).

    `None` if there are no bars within that window (e.g. still premarket, or no data).
    """
    window_start = _minutes_since_midnight(SESSION_OPEN)
    window_end = window_start + minutes
    window_bars = [
        bar
        for bar in intraday_bars
        if window_start <= _minutes_since_midnight(eastern_time(bar.timestamp)) < window_end
    ]
    if not window_bars:
        return None
    return OpeningRange(
        high=max(bar.high for bar in window_bars), low=min(bar.low for bar in window_bars)
    )


def is_opening_range_breakout(opening_range: OpeningRange, latest_price: float) -> bool:
    """True if `latest_price` has broken above the opening range high."""
    return latest_price > opening_range.high


def is_opening_range_breakdown(opening_range: OpeningRange, latest_price: float) -> bool:
    """True if `latest_price` has broken below the opening range low."""
    return latest_price < opening_range.low


def _minutes_since_midnight(value: time) -> int:
    return value.hour * 60 + value.minute
