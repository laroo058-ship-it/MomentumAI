from datetime import UTC, datetime

from app.confidence.models import ConfidenceGrade, ConfidenceResult
from app.confidence.reasons import build_reasons, build_warnings
from app.confidence.weights import ConfidenceWeights
from app.core.schemas.indicators import IndicatorSnapshot
from app.core.schemas.market_data import MarketSnapshot
from app.core.schemas.scanner import ScanResult
from app.core.schemas.strategy import StrategyMatch


class ConfidenceEngine:
    """Explainable Trade Confidence: every awarded point comes with a `ConfidenceReason`,
    every caution comes with a warning -- never a black-box number.

    Combines four typed inputs -- a `MarketSnapshot` (for market-wide breadth), an
    `IndicatorSnapshot` (VWAP), a `ScanResult` (gap/RVOL/float/price, the scanner's own
    report card), and a `StrategyMatch` (whether a `Strategy` matched, and its win rate)
    -- into one `ConfidenceResult`. Unlike the geometric-mean five-factor design this
    replaces, there's no blending: `score` is the plain sum of every fired reason's
    points, `confidence` is that sum clamped to `[0, 100]`, and `grade` buckets
    `confidence` into a letter grade -- all three trace directly back to `reasons`,
    nothing is derived from a hidden calculation. `warnings` add qualitative context
    (e.g. a strategy mismatch, weak market breadth) without a hidden point deduction.

    Every threshold and points value is config-driven via `ConfidenceWeights` (in turn
    sourced from `ConfidenceSettings`, see `app.config.settings`) -- nothing is
    hardcoded here. A transparent v1 heuristic, in the same spirit as
    `ScoringEngine`/`PatternEngine`/`WatchlistScorer` -- tunable weights, not a
    backtested model.
    """

    def __init__(self, *, weights: ConfidenceWeights | None = None) -> None:
        self._weights = weights if weights is not None else ConfidenceWeights.from_settings()

    def score(
        self,
        market: MarketSnapshot,
        indicators: IndicatorSnapshot,
        scan_result: ScanResult,
        strategy: StrategyMatch,
        *,
        now: datetime | None = None,
    ) -> ConfidenceResult:
        """Score one symbol into a `ConfidenceResult`, explaining every point awarded."""
        reasons = build_reasons(market, indicators, scan_result, strategy, self._weights)
        warnings = build_warnings(market, strategy, self._weights)

        score = sum(reason.points for reason in reasons)
        confidence = max(0.0, min(100.0, score))

        return ConfidenceResult(
            symbol=scan_result.symbol,
            score=score,
            confidence=confidence,
            grade=self._grade(confidence),
            reasons=reasons,
            warnings=warnings,
            timestamp=now or datetime.now(UTC),
        )

    def _grade(self, confidence: float) -> ConfidenceGrade:
        weights = self._weights
        if confidence >= weights.grade_a_min:
            return ConfidenceGrade.A
        if confidence >= weights.grade_b_min:
            return ConfidenceGrade.B
        if confidence >= weights.grade_c_min:
            return ConfidenceGrade.C
        if confidence >= weights.grade_d_min:
            return ConfidenceGrade.D
        return ConfidenceGrade.F
