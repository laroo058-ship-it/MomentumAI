from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.core.schemas.session import MarketSession


class PriceBar(BaseModel):
    """A single daily OHLCV bar for a symbol."""

    model_config = ConfigDict(frozen=True)

    date: date
    open: float
    high: float
    low: float
    close: float
    volume: int


class IntradayBar(BaseModel):
    """A single sub-daily OHLCV bar for a symbol (e.g. 1m/5m), timestamped, not just dated."""

    model_config = ConfigDict(frozen=True)

    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: int


class StockQuote(BaseModel):
    """A single point-in-time quote for a symbol -- last price, volume, and when.

    `previous_close` is optional -- `None` unless the source provider supplies it (no
    live quote source populates it yet, see `app.providers.implementations`). It exists
    for advance/decline-style comparisons (e.g. the Confidence Engine's market breadth
    check, `app.confidence.reasons`) that need a per-symbol reference price rather than
    a snapshot-wide statistic.
    """

    model_config = ConfigDict(frozen=True)

    symbol: str
    price: float
    volume: int
    timestamp: datetime
    previous_close: float | None = None


class MarketSnapshot(BaseModel):
    """A snapshot of multiple symbols' quotes at a point in time, tagged with the session."""

    model_config = ConfigDict(frozen=True)

    timestamp: datetime
    session: MarketSession
    quotes: list[StockQuote] = Field(default_factory=list)
