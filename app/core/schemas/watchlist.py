from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.core.schemas.market_data import StockQuote


class ScoreReason(BaseModel):
    """One factor's contribution to a watchlist entry's score -- explainable, not a black box."""

    model_config = ConfigDict(frozen=True)

    label: str
    points: float


class WatchlistIndicators(BaseModel):
    """The subset of technical indicators tracked for a watchlist entry."""

    model_config = ConfigDict(frozen=True)

    ema9: float | None = None
    ema20: float | None = None
    atr: float | None = None


class WatchlistEntry(BaseModel):
    """A watched symbol's current state: live quote, indicators, and an explainable score.

    Structured (not a dict) so downstream consumers -- alerts, CLI display, a future
    dashboard -- get typed fields instead of parsing keys. `can_trade` is `None` unless
    a `Strategy` was configured on the `WatchlistManager` that produced this entry.
    """

    model_config = ConfigDict(frozen=True)

    symbol: str
    quote: StockQuote
    indicators: WatchlistIndicators
    score: float
    reasons: list[ScoreReason] = Field(default_factory=list)
    can_trade: bool | None = None
    timestamp: datetime


class Alert(BaseModel):
    """A triggered alert for a watched symbol, summarizing why it fired.

    `reasons` carries the entry's own `ScoreReason`s at the moment the alert fired --
    the same explainable breakdown the score itself is built from -- so an alert says
    not just *that* a stock became a candidate, but *why*.
    """

    model_config = ConfigDict(frozen=True)

    symbol: str
    rule_name: str
    message: str
    reasons: list[ScoreReason] = Field(default_factory=list)
    triggered_at: datetime
