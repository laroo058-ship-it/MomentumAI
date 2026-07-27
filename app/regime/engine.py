import statistics

from app.core.schemas.regime import RegimeInput, RegimeResult, RegimeType


class MarketRegimeEngine:
    """Classifies a price series into a market regime using trend and volatility heuristics.

    This is deliberately self-contained: it takes a price series in and returns a
    classification out, with no data ingestion or broker connectivity of any kind.
    Constructor defaults mirror `RegimeSettings` (`app/config/settings.py`) so this stays
    directly usable/testable standalone -- `momentumai classify` resolves the actual
    thresholds from `get_settings().regime`, not these literals.
    """

    def __init__(
        self, *, trend_threshold: float = 0.02, volatility_threshold: float = 0.02
    ) -> None:
        self._trend_threshold = trend_threshold
        self._volatility_threshold = volatility_threshold

    def classify(self, data: RegimeInput) -> RegimeResult:
        """Classify `data.prices` into a `RegimeResult` (regime, confidence, metrics)."""
        returns = self._daily_returns(data.prices)
        total_return = (data.prices[-1] - data.prices[0]) / data.prices[0]
        volatility = statistics.pstdev(returns) if len(returns) > 1 else 0.0

        regime = self._classify_regime(total_return, volatility)
        confidence = self._confidence(regime, total_return, volatility)

        return RegimeResult(
            symbol=data.symbol,
            regime=regime,
            confidence=confidence,
            metrics={"total_return": total_return, "volatility": volatility},
        )

    def _classify_regime(self, total_return: float, volatility: float) -> RegimeType:
        if volatility >= self._volatility_threshold:
            return RegimeType.HIGH_VOLATILITY
        if total_return >= self._trend_threshold:
            return RegimeType.BULL
        if total_return <= -self._trend_threshold:
            return RegimeType.BEAR
        return RegimeType.SIDEWAYS

    def _confidence(self, regime: RegimeType, total_return: float, volatility: float) -> float:
        if regime is RegimeType.HIGH_VOLATILITY:
            return self._clamp(volatility / (self._volatility_threshold * 2))
        if regime is RegimeType.SIDEWAYS:
            return self._clamp(1 - abs(total_return) / self._trend_threshold)
        return self._clamp(abs(total_return) / (self._trend_threshold * 2))

    @staticmethod
    def _clamp(value: float) -> float:
        return max(0.0, min(1.0, value))

    @staticmethod
    def _daily_returns(prices: list[float]) -> list[float]:
        return [(prices[i] - prices[i - 1]) / prices[i - 1] for i in range(1, len(prices))]
