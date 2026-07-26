from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.core.schemas.indicators import IndicatorSnapshot
from app.core.schemas.market_data import IntradayBar, PriceBar


class PatternContext(BaseModel):
    """Everything a `PatternDetector` needs to evaluate one symbol at a point in time --
    the only input `PatternEngine`/`PatternRegistry` pass to detectors.

    Deliberately depends only on `app.core` (`PriceBar`, `IntradayBar`,
    `IndicatorSnapshot`) -- never `app.scanner` or `app.indicators` -- so `app.patterns`
    stays a leaf package. `indicators` is expected pre-computed by whoever builds the
    context (e.g. `app.indicators.engine.IndicatorEngine`); detectors read
    `indicators.vwap`/`.opening_range`/`.support_resistance`/etc. rather than
    recomputing them, so pattern detection never duplicates indicator logic.
    """

    model_config = ConfigDict(frozen=True)

    symbol: str
    bars: list[PriceBar] = Field(default_factory=list)
    intraday_bars: list[IntradayBar] = Field(default_factory=list)
    price: float | None = None
    indicators: IndicatorSnapshot | None = None
    timestamp: datetime
