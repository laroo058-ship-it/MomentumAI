from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.confidence.models import ConfidenceResult
from app.core.schemas.indicators import IndicatorSnapshot
from app.core.schemas.regime import RegimeType
from app.core.schemas.scanner import ScanResult
from app.decision.record import DecisionRecord
from app.patterns.models import PatternMatch


class FeatureVector(BaseModel):
    """The market state used to make one decision, captured as one typed record.

    This is **not** training data -- there's no label, no outcome, nothing ML-shaped
    about it (see `docs/CORE_SPEC.md`'s Replay Philosophy). It's a structured research
    dataset: a snapshot of the inputs a `DecisionEngine`/`TradePlanner` run actually
    saw, suitable for later analysis (e.g. "how often does `ema_alignment=True`
    coincide with a `PLANNED` decision?") without re-deriving it from raw provider
    data. `shares_float` renames the task's "float" field -- see `TradePlan.expected_r`
    for the same builtin-name-avoidance reasoning.
    """

    model_config = ConfigDict(frozen=True)

    symbol: str
    timestamp: datetime
    gap_percent: float | None
    relative_volume: float | None
    shares_float: int | None
    price: float | None
    vwap_distance_pct: float | None
    ema_alignment: bool | None
    market_regime: RegimeType
    pattern: str | None
    confidence: float
    score: float


def build_feature_vector(
    scan_result: ScanResult,
    indicators: IndicatorSnapshot,
    decision: DecisionRecord,
    confidence: ConfidenceResult,
    *,
    pattern_match: PatternMatch | None = None,
) -> FeatureVector:
    """Build a `FeatureVector` from already-computed results.

    Doesn't change `DecisionEngine`/`TradePlanner`'s responsibilities -- this is a
    separate, additive function either can be run through afterward, not a method on
    either class.
    """
    vwap = indicators.vwap if indicators.vwap is not None else scan_result.vwap
    vwap_distance_pct = None
    if scan_result.price is not None and vwap is not None and vwap > 0:
        vwap_distance_pct = (scan_result.price - vwap) / vwap * 100

    ema_alignment = None
    if indicators.ema9 is not None and indicators.ema20 is not None:
        ema_alignment = indicators.ema9 > indicators.ema20

    return FeatureVector(
        symbol=scan_result.symbol,
        timestamp=decision.timestamp,
        gap_percent=scan_result.gap_pct,
        relative_volume=scan_result.rvol,
        shares_float=scan_result.shares_float,
        price=scan_result.price,
        vwap_distance_pct=vwap_distance_pct,
        ema_alignment=ema_alignment,
        market_regime=decision.market_regime,
        pattern=pattern_match.pattern_name if pattern_match is not None else None,
        confidence=confidence.confidence,
        score=confidence.score,
    )
