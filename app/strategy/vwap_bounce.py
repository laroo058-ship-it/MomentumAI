from app.config.settings import StrategySettings
from app.core.schemas.regime import RegimeType
from app.strategy.trading_strategy import SinglePatternStrategy


class VwapBounceStrategy(SinglePatternStrategy):
    """Support play off a dip to/below VWAP followed by reclaiming it -- pairs with
    `app.patterns.vwap_bounce.VwapBounceDetector`'s `vwap_bounce` `PatternMatch`."""

    STRATEGY_NAME = "vwap_bounce"
    PATTERN_NAME = "vwap_bounce"
    PREFERRED_REGIME = RegimeType.BULL

    @classmethod
    def from_settings(cls, settings: StrategySettings) -> "VwapBounceStrategy":
        return cls(regime_mismatch_penalty=settings.regime_mismatch_penalty)
