from datetime import datetime

from pydantic import BaseModel, ConfigDict


class StrategyMatch(BaseModel):
    """Whether a `Strategy` (`app.strategy.base`) matched a symbol's current setup.

    `win_rate` has no real data source yet -- Paper Trading/Backtester (Sprints 8/10)
    haven't been built, so it's `None` ("no history yet") rather than a fabricated 0,
    the same placeholder convention `ConfidenceEngine` (Sprint 2) used for strategy win
    rate before this model existed. Callers -- e.g. `app.confidence` -- should treat
    `None` as neutral, not as a penalty.
    """

    model_config = ConfigDict(frozen=True)

    symbol: str
    strategy_name: str
    matched: bool
    win_rate: float | None = None
    timestamp: datetime
