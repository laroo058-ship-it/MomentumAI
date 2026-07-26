from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from app.confidence.models import ConfidenceReason, ConfidenceResult
from app.core.schemas.indicators import IndicatorSnapshot
from app.core.schemas.scanner import ScanResult
from app.decision.record import DecisionRecord
from app.patterns.models import PatternMatch


class Feature(StrEnum):
    """The fixed taxonomy of named features `FeatureAttribution` reports on.

    `CONFIDENCE`/`RESEARCH_PROFILE`/`TRADE_PLANNER` were added in Sprint 6 to extend
    this same taxonomy for `app.strategy.attribution.build_strategy_attribution()` --
    see that module -- rather than defining a parallel enum for strategy-level
    attribution.
    """

    GAP = "gap"
    RELATIVE_VOLUME = "relative_volume"
    FLOAT = "float"
    VWAP = "vwap"
    EMA_ALIGNMENT = "ema_alignment"
    MARKET_REGIME = "market_regime"
    NEWS = "news"
    PATTERN = "pattern"
    CONFIDENCE = "confidence"
    RESEARCH_PROFILE = "research_profile"
    TRADE_PLANNER = "trade_planner"


class FeatureContribution(BaseModel):
    """One named feature's contribution to a decision, with a human-readable
    explanation -- never just a bare number.

    `contribution` is the feature's actual `ConfidenceReason.points` when the feature
    is one `ConfidenceEngine` scores (`GAP`/`RELATIVE_VOLUME`/`FLOAT`/`VWAP`) or a
    `PatternMatch.confidence` (`PATTERN`, which does carry a real score). For features
    `ConfidenceEngine` doesn't score at all yet (`EMA_ALIGNMENT`/`MARKET_REGIME`/
    `NEWS`) -- see `docs/CORE_SPEC.md`'s Decision Pipeline section -- `contribution` is
    `0.0` and `explanation` is purely informational; it does not mean "this feature is
    unimportant," only that today's confidence math doesn't assign it points.
    """

    model_config = ConfigDict(frozen=True)

    feature: Feature
    contribution: float
    explanation: str


class FeatureAttribution(BaseModel):
    """A structured breakdown of *why* a symbol scored the way it did -- "Confidence =
    92" replaced by one named, individually explained `FeatureContribution` per
    feature in `Feature`.
    """

    model_config = ConfigDict(frozen=True)

    symbol: str
    contributions: list[FeatureContribution] = Field(default_factory=list)
    timestamp: datetime


def _find_reason(confidence: ConfidenceResult, prefix: str) -> ConfidenceReason | None:
    for reason in confidence.reasons:
        if reason.label.startswith(prefix):
            return reason
    return None


def _gap_contribution(confidence: ConfidenceResult, scan_result: ScanResult) -> FeatureContribution:
    reason = _find_reason(confidence, "Gap")
    if reason is not None:
        return FeatureContribution(
            feature=Feature.GAP, contribution=reason.points, explanation=reason.label
        )
    explanation = (
        f"Gap {abs(scan_result.gap_pct):.1f}% did not exceed the configured threshold"
        if scan_result.gap_pct is not None
        else "No gap data available"
    )
    return FeatureContribution(feature=Feature.GAP, contribution=0.0, explanation=explanation)


def _relative_volume_contribution(
    confidence: ConfidenceResult, scan_result: ScanResult
) -> FeatureContribution:
    reason = _find_reason(confidence, "RVOL")
    if reason is not None:
        return FeatureContribution(
            feature=Feature.RELATIVE_VOLUME, contribution=reason.points, explanation=reason.label
        )
    explanation = (
        f"RVOL {scan_result.rvol:.1f}x did not exceed the configured threshold"
        if scan_result.rvol is not None
        else "No relative volume data available"
    )
    return FeatureContribution(
        feature=Feature.RELATIVE_VOLUME, contribution=0.0, explanation=explanation
    )


def _float_contribution(
    confidence: ConfidenceResult, scan_result: ScanResult
) -> FeatureContribution:
    reason = _find_reason(confidence, "Float")
    if reason is not None:
        return FeatureContribution(
            feature=Feature.FLOAT, contribution=reason.points, explanation=reason.label
        )
    explanation = (
        f"Float {scan_result.shares_float / 1_000_000:.1f}M did not meet the configured threshold"
        if scan_result.shares_float is not None
        else "No float data available"
    )
    return FeatureContribution(feature=Feature.FLOAT, contribution=0.0, explanation=explanation)


def _vwap_contribution(confidence: ConfidenceResult) -> FeatureContribution:
    reason = _find_reason(confidence, "Above VWAP")
    if reason is not None:
        return FeatureContribution(
            feature=Feature.VWAP, contribution=reason.points, explanation=reason.label
        )
    return FeatureContribution(
        feature=Feature.VWAP, contribution=0.0, explanation="Price is not above VWAP"
    )


def _ema_alignment_contribution(indicators: IndicatorSnapshot) -> FeatureContribution:
    ema9, ema20 = indicators.ema9, indicators.ema20
    if ema9 is None or ema20 is None:
        explanation = "EMA9/EMA20 unavailable"
    elif ema9 > ema20:
        explanation = "EMA9 above EMA20 (bullish alignment)"
    else:
        explanation = "EMA9 at or below EMA20 (no bullish alignment)"
    # Not currently scored by ConfidenceEngine (see docs/CORE_SPEC.md) -- informational only.
    return FeatureContribution(
        feature=Feature.EMA_ALIGNMENT, contribution=0.0, explanation=explanation
    )


def _market_regime_contribution(decision: DecisionRecord) -> FeatureContribution:
    explanation = f"Market regime: {decision.market_regime.value}"
    if "Bullish market regime" in decision.reasons:
        explanation += " (a Decision Record reason, though not a scored confidence point)"
    return FeatureContribution(
        feature=Feature.MARKET_REGIME, contribution=0.0, explanation=explanation
    )


def _news_contribution(scan_result: ScanResult) -> FeatureContribution:
    explanation = (
        f"Catalyst tagged: {scan_result.catalyst}" if scan_result.catalyst else "No catalyst tagged"
    )
    return FeatureContribution(feature=Feature.NEWS, contribution=0.0, explanation=explanation)


def _pattern_contribution(pattern_match: PatternMatch | None) -> FeatureContribution:
    if pattern_match is None:
        return FeatureContribution(
            feature=Feature.PATTERN, contribution=0.0, explanation="No pattern matched"
        )
    explanation = f"{pattern_match.pattern_name} matched"
    if pattern_match.reasons:
        explanation += " (" + "; ".join(pattern_match.reasons) + ")"
    return FeatureContribution(
        feature=Feature.PATTERN, contribution=pattern_match.confidence, explanation=explanation
    )


def build_feature_attribution(
    scan_result: ScanResult,
    indicators: IndicatorSnapshot,
    confidence: ConfidenceResult,
    decision: DecisionRecord,
    *,
    pattern_match: PatternMatch | None = None,
) -> FeatureAttribution:
    """Build a `FeatureAttribution` entirely from already-computed results -- never
    recomputes a threshold or score `ConfidenceEngine`/`DecisionEngine`/`PatternEngine`
    already did; where a feature isn't part of today's confidence math, it's reported
    with `contribution=0.0` rather than an invented number (see `FeatureContribution`).
    """
    contributions = [
        _gap_contribution(confidence, scan_result),
        _relative_volume_contribution(confidence, scan_result),
        _float_contribution(confidence, scan_result),
        _vwap_contribution(confidence),
        _ema_alignment_contribution(indicators),
        _market_regime_contribution(decision),
        _news_contribution(scan_result),
        _pattern_contribution(pattern_match),
    ]
    return FeatureAttribution(
        symbol=scan_result.symbol, contributions=contributions, timestamp=decision.timestamp
    )
