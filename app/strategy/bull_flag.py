from app.config.settings import StrategySettings
from app.core.schemas.regime import RegimeType
from app.strategy.trading_strategy import SinglePatternStrategy


class BullFlagStrategy(SinglePatternStrategy):
    """Continuation play off a sharp rally (pole) followed by a tight consolidation
    (flag) -- pairs with `app.patterns.bull_flag.BullFlagDetector`'s `bull_flag`
    `PatternMatch`."""

    STRATEGY_NAME = "bull_flag"
    PATTERN_NAME = "bull_flag"
    PREFERRED_REGIME = RegimeType.BULL

    @classmethod
    def from_settings(cls, settings: StrategySettings) -> "BullFlagStrategy":
        return cls(regime_mismatch_penalty=settings.regime_mismatch_penalty)
