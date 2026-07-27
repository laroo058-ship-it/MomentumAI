from datetime import UTC, datetime

from app.core.pipeline import Stage
from app.core.schemas.scanner import ScanCandidate, ScanResult


class ScoringEngine(Stage[ScanCandidate, ScanCandidate]):
    """Attaches a composite ranking score in [0, 100] to each candidate and sorts, highest first.

    A transparent, weighted point system across the scanner's signals -- not a
    tuned/backtested model. Each component saturates at its configured weight once its
    reference value is reached; components with missing data (e.g. float/market cap
    while those providers are still stubs) contribute zero rather than raising. Runs
    mid-pipeline (not at the end) so later stages -- Indicator Engine, Pattern Engine,
    Trade Planner -- still have `candidate.bars` and other fields available.

    Default weights sum to 100: gap 20, RVOL 20, float 15, market cap 10, news 10,
    VWAP 10, patterns up to 15 (5 per match).
    """

    name = "scoring_engine"

    def __init__(
        self,
        *,
        gap_weight: float = 20.0,
        gap_reference_pct: float = 50.0,
        rvol_weight: float = 20.0,
        rvol_reference: float = 20.0,
        float_weight: float = 15.0,
        float_full_points_max: int = 10_000_000,
        float_zero_points_at: int = 50_000_000,
        market_cap_weight: float = 10.0,
        market_cap_full_points_max: float = 50_000_000.0,
        market_cap_zero_points_at: float = 500_000_000.0,
        news_weight: float = 10.0,
        vwap_weight: float = 10.0,
        pattern_points_per_match: float = 5.0,
        pattern_weight_cap: float = 15.0,
    ) -> None:
        self._gap_weight = gap_weight
        self._gap_reference_pct = gap_reference_pct
        self._rvol_weight = rvol_weight
        self._rvol_reference = rvol_reference
        self._float_weight = float_weight
        self._float_full_points_max = float_full_points_max
        self._float_zero_points_at = float_zero_points_at
        self._market_cap_weight = market_cap_weight
        self._market_cap_full_points_max = market_cap_full_points_max
        self._market_cap_zero_points_at = market_cap_zero_points_at
        self._news_weight = news_weight
        self._vwap_weight = vwap_weight
        self._pattern_points_per_match = pattern_points_per_match
        self._pattern_weight_cap = pattern_weight_cap

    def apply(self, candidates: list[ScanCandidate]) -> list[ScanCandidate]:
        """Score every candidate and sort the result, highest score first."""
        scored = [
            candidate.model_copy(update={"score": self._compute_score(candidate)})
            for candidate in candidates
        ]
        return sorted(scored, key=lambda candidate: candidate.score or 0.0, reverse=True)

    def _compute_score(self, candidate: ScanCandidate) -> float:
        return (
            self._gap_component(candidate)
            + self._rvol_component(candidate)
            + self._float_component(candidate)
            + self._market_cap_component(candidate)
            + self._news_component(candidate)
            + self._vwap_component(candidate)
            + self._pattern_component(candidate)
        )

    def _gap_component(self, candidate: ScanCandidate) -> float:
        gap = abs(candidate.gap_pct or 0.0)
        return self._scale_up(gap, self._gap_reference_pct, self._gap_weight)

    def _rvol_component(self, candidate: ScanCandidate) -> float:
        return self._scale_up(candidate.rvol or 0.0, self._rvol_reference, self._rvol_weight)

    def _float_component(self, candidate: ScanCandidate) -> float:
        if candidate.shares_float is None:
            return 0.0
        return self._scale_down(
            candidate.shares_float,
            self._float_full_points_max,
            self._float_zero_points_at,
            self._float_weight,
        )

    def _market_cap_component(self, candidate: ScanCandidate) -> float:
        if candidate.market_cap is None:
            return 0.0
        return self._scale_down(
            candidate.market_cap,
            self._market_cap_full_points_max,
            self._market_cap_zero_points_at,
            self._market_cap_weight,
        )

    def _news_component(self, candidate: ScanCandidate) -> float:
        return self._news_weight if candidate.catalyst else 0.0

    def _vwap_component(self, candidate: ScanCandidate) -> float:
        if candidate.vwap is None or candidate.price is None:
            return 0.0
        return self._vwap_weight if candidate.price > candidate.vwap else 0.0

    def _pattern_component(self, candidate: ScanCandidate) -> float:
        points = len(candidate.patterns) * self._pattern_points_per_match
        return min(points, self._pattern_weight_cap)

    @staticmethod
    def _scale_up(value: float, reference: float, weight: float) -> float:
        """0 at value=0, full `weight` once `value` reaches `reference`."""
        if reference <= 0:
            return 0.0
        return min(value / reference, 1.0) * weight

    @staticmethod
    def _scale_down(value: float, full_at: float, zero_at: float, weight: float) -> float:
        """Full `weight` at/below `full_at`, 0 at/above `zero_at`, linear between."""
        if value <= full_at:
            return weight
        if value >= zero_at:
            return 0.0
        return (1 - (value - full_at) / (zero_at - full_at)) * weight


def to_scan_results(
    candidates: list[ScanCandidate], *, scanned_at: datetime | None = None
) -> list[ScanResult]:
    """Materialize scored candidates into `ScanResult` report-card snapshots."""
    timestamp = scanned_at or datetime.now(UTC)
    return [
        ScanResult(
            symbol=candidate.symbol,
            price=candidate.price,
            gap_pct=candidate.gap_pct,
            rvol=candidate.rvol,
            shares_float=candidate.shares_float,
            market_cap=candidate.market_cap,
            catalyst=candidate.catalyst,
            vwap=candidate.vwap,
            above_vwap=_above_vwap(candidate),
            ema9=candidate.ema9,
            ema20=candidate.ema20,
            atr=candidate.atr,
            matched_criteria=candidate.matched_criteria,
            patterns=candidate.patterns,
            score=candidate.score or 0.0,
            scanned_at=timestamp,
        )
        for candidate in candidates
    ]


def _above_vwap(candidate: ScanCandidate) -> bool | None:
    if candidate.price is None or candidate.vwap is None:
        return None
    return candidate.price > candidate.vwap
