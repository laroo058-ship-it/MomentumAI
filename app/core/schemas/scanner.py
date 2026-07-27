from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from app.core.schemas.market_data import PriceBar


class PatternType(StrEnum):
    """Chart patterns the Pattern Engine can detect from a candidate's price bars."""

    NEW_HIGH = "new_high"
    HIGHER_HIGHS_HIGHER_LOWS = "higher_highs_higher_lows"
    RANGE_BREAKOUT = "range_breakout"
    BULL_FLAG = "bull_flag"


class ScanCandidate(BaseModel):
    """A symbol's accumulated working state as it flows through the pipeline.

    Each stage produces a new `ScanCandidate` (via `model_copy`) with whatever it
    computed filled in; earlier stages' fields are carried forward untouched. `bars`
    is populated once by the Market Data stage and read (not re-fetched) by every
    stage after it.
    """

    model_config = ConfigDict(frozen=True)

    symbol: str
    bars: list[PriceBar] = Field(default_factory=list)
    price: float | None = None
    gap_pct: float | None = None
    rvol: float | None = None
    shares_float: int | None = None
    shares_outstanding: int | None = None
    market_cap: float | None = None
    catalyst: str | None = None
    vwap: float | None = None
    premarket_high: float | None = None
    ema9: float | None = None
    ema20: float | None = None
    atr: float | None = None
    matched_criteria: list[str] = Field(default_factory=list)
    patterns: list[PatternType] = Field(default_factory=list)
    score: float | None = None


class ScanResult(BaseModel):
    """A materialized report-card snapshot of a scored candidate, for display/persistence."""

    model_config = ConfigDict(frozen=True)

    symbol: str
    price: float | None
    gap_pct: float | None
    rvol: float | None
    shares_float: int | None
    market_cap: float | None
    catalyst: str | None
    vwap: float | None
    above_vwap: bool | None
    ema9: float | None
    ema20: float | None
    atr: float | None
    matched_criteria: list[str]
    patterns: list[PatternType]
    score: float
    scanned_at: datetime
