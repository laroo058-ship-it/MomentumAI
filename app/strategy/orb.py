from app.config.settings import StrategySettings
from app.core.schemas.regime import RegimeType
from app.strategy.trading_strategy import SinglePatternStrategy


class OrbStrategy(SinglePatternStrategy):
    """Breakout play off price clearing the opening range high -- pairs with
    `app.patterns.orb.OpeningRangeBreakoutDetector`'s `opening_range_breakout`
    `PatternMatch`."""

    STRATEGY_NAME = "orb"
    PATTERN_NAME = "opening_range_breakout"
    PREFERRED_REGIME = RegimeType.BULL

    @classmethod
    def from_settings(cls, settings: StrategySettings) -> "OrbStrategy":
        return cls(regime_mismatch_penalty=settings.regime_mismatch_penalty)
