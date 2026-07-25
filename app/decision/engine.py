from datetime import UTC, datetime

from app.confidence.models import ConfidenceResult
from app.config.settings import DecisionSettings, get_settings
from app.core.schemas.indicators import IndicatorSnapshot
from app.core.schemas.regime import RegimeType
from app.core.schemas.scanner import ScanResult
from app.core.schemas.strategy import StrategyMatch
from app.decision.models import Target
from app.decision.record import DecisionRecord


class DecisionEngine:
    """Turns one candidate's already-computed `ScanResult`, `IndicatorSnapshot`,
    `StrategyMatch`, and `ConfidenceResult` into one final `DecisionRecord` -- a plan
    idea, never an order. No broker/order integration of any kind.

    Unlike `ScoringEngine`/`ConfidenceEngine`, this doesn't compute a new score -- it
    composes decisions others already made (the scanner's report card, the strategy
    match, the confidence breakdown) plus a market-regime read and entry/stop/target
    levels, and gates entry/stop/targets behind three checks (all config-driven via
    `DecisionSettings`, nothing hardcoded):

    - a price must be present (can't plan levels without one)
    - `confidence.confidence` must be at or above `min_confidence_for_entry`
    - the regime read below must not be `BEAR` (this is a long-only scanner)

    `market_regime` is a lightweight, self-contained heuristic over the point-in-time
    `IndicatorSnapshot` (EMA9/EMA20 alignment for trend, ATR/price ratio for
    volatility) -- deliberately *not* `MarketRegimeEngine`, which classifies a price
    *series* that isn't part of this engine's inputs. Every gate that withholds
    entry/stop/targets, and every reason a point was awarded upstream, surfaces as a
    plain string in `warnings`/`reasons` -- nothing is a black box.
    """

    def __init__(self, *, settings: DecisionSettings | None = None) -> None:
        self._settings = settings if settings is not None else get_settings().decision

    def decide(
        self,
        scan_result: ScanResult,
        indicators: IndicatorSnapshot,
        strategy: StrategyMatch,
        confidence: ConfidenceResult,
        *,
        now: datetime | None = None,
    ) -> DecisionRecord:
        """Compose one candidate's already-computed results into a final `DecisionRecord`."""
        market_regime = self._classify_regime(scan_result, indicators)
        reasons = [reason.label for reason in confidence.reasons]
        warnings = list(confidence.warnings)

        if market_regime is RegimeType.BULL:
            reasons.append("Bullish market regime")
        if market_regime is RegimeType.HIGH_VOLATILITY:
            warnings.append("High volatility regime -- stop/targets may be unreliable")

        entry, stop, targets = None, None, []
        blocker = self._entry_blocker(scan_result, confidence, market_regime)
        if blocker is not None:
            warnings.append(blocker)
        else:
            entry, stop, targets = self._plan_levels(scan_result)
            if stop is None:
                warnings.append("Stop would be at or above entry -- stop/targets withheld")

        return DecisionRecord(
            symbol=scan_result.symbol,
            strategy=strategy.strategy_name,
            confidence=confidence.confidence,
            market_regime=market_regime,
            entry=entry,
            stop=stop,
            targets=targets,
            reasons=reasons,
            warnings=warnings,
            timestamp=now or datetime.now(UTC),
        )

    def _entry_blocker(
        self, scan_result: ScanResult, confidence: ConfidenceResult, market_regime: RegimeType
    ) -> str | None:
        if scan_result.price is None:
            return "No price available -- entry/stop/targets withheld"
        if confidence.confidence < self._settings.min_confidence_for_entry:
            return (
                f"Confidence below {self._settings.min_confidence_for_entry:.0f} "
                "-- entry/stop/targets withheld"
            )
        if market_regime is RegimeType.BEAR:
            return "Bearish regime -- entry/stop/targets withheld (long-only)"
        return None

    def _classify_regime(
        self, scan_result: ScanResult, indicators: IndicatorSnapshot
    ) -> RegimeType:
        price = scan_result.price
        if (
            price is not None
            and price > 0
            and indicators.atr is not None
            and (indicators.atr / price) >= self._settings.high_volatility_atr_ratio
        ):
            return RegimeType.HIGH_VOLATILITY

        ema9, ema20 = indicators.ema9, indicators.ema20
        if price is not None and ema9 is not None and ema20 is not None:
            if price > ema9 > ema20:
                return RegimeType.BULL
            if price < ema9 < ema20:
                return RegimeType.BEAR

        return RegimeType.SIDEWAYS

    def _plan_levels(
        self, scan_result: ScanResult
    ) -> tuple[float | None, float | None, list[Target]]:
        entry = scan_result.price
        if entry is None:
            return None, None, []

        stop = entry * (1 - self._settings.stop_pct)
        risk_per_share = entry - stop
        if risk_per_share <= 0:
            return entry, None, []

        targets = [
            Target(
                label=f"{multiple:g}R",
                price=entry + multiple * risk_per_share,
                reward_multiple=multiple,
            )
            for multiple in self._settings.reward_multiples
        ]
        return entry, stop, targets
