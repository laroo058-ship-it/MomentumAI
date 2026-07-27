from app.config.settings import StrategySettings
from app.core.schemas.regime import RegimeType
from app.strategy.trading_strategy import SinglePatternStrategy


class GapAndGoStrategy(SinglePatternStrategy):
    """Continuation play off a large overnight gap that's still holding -- pairs with
    `app.patterns.gap_go.GapAndGoDetector`'s `gap_and_go` `PatternMatch`."""

    STRATEGY_NAME = "gap_and_go"
    PATTERN_NAME = "gap_and_go"
    PREFERRED_REGIME = RegimeType.BULL

    @classmethod
    def from_settings(cls, settings: StrategySettings) -> "GapAndGoStrategy":
        return cls(regime_mismatch_penalty=settings.regime_mismatch_penalty)
