from app.config.settings import StrategySettings
from app.core.schemas.regime import RegimeType
from app.strategy.trading_strategy import SinglePatternStrategy


class EmaPullbackStrategy(SinglePatternStrategy):
    """Continuation play off an uptrend (EMA9 > EMA20) with price pulled back near
    EMA9 -- pairs with `app.patterns.ema_pullback.EmaPullbackDetector`'s
    `ema_pullback` `PatternMatch`."""

    STRATEGY_NAME = "ema_pullback"
    PATTERN_NAME = "ema_pullback"
    PREFERRED_REGIME = RegimeType.BULL

    @classmethod
    def from_settings(cls, settings: StrategySettings) -> "EmaPullbackStrategy":
        return cls(regime_mismatch_penalty=settings.regime_mismatch_penalty)
