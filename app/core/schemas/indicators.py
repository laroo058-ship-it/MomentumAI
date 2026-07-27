from datetime import datetime

from pydantic import BaseModel, ConfigDict


class OpeningRange(BaseModel):
    """The high/low established in the first N minutes of the regular session."""

    model_config = ConfigDict(frozen=True)

    high: float
    low: float


class SupportResistance(BaseModel):
    """The most recent support (low) and resistance (high) levels over a lookback window."""

    model_config = ConfigDict(frozen=True)

    support: float
    resistance: float


class IndicatorSnapshot(BaseModel):
    """Every indicator computed for a symbol at a point in time, in one typed object.

    Composes EMA9/EMA20/ATR (from the scanner's own `IndicatorEngine`), VWAP and RVOL
    (from `app.core.indicator_math`), and Opening Range / Support-Resistance (new
    detectors in `app/indicators/`) -- see `app.indicators.engine.IndicatorEngine`.
    Any field is `None` if there wasn't enough data to compute it.
    """

    model_config = ConfigDict(frozen=True)

    symbol: str
    ema9: float | None = None
    ema20: float | None = None
    atr: float | None = None
    vwap: float | None = None
    rvol: float | None = None
    opening_range: OpeningRange | None = None
    support_resistance: SupportResistance | None = None
    timestamp: datetime
