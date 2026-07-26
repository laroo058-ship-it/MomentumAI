from app.config.settings import PatternSettings
from app.patterns.base import PatternDetector
from app.patterns.context import PatternContext
from app.patterns.models import PatternMatch


class EmaPullbackDetector(PatternDetector):
    """A shallow pullback to EMA9 within an established uptrend (EMA9 > EMA20).

    Reads EMA9/EMA20 from `context.indicators` (computed elsewhere -- see
    `app.scanner.indicators.IndicatorEngine`) rather than recomputing them.
    """

    name = "ema_pullback"

    def __init__(self, *, max_distance_pct: float = 2.0) -> None:
        self._max_distance_pct = max_distance_pct

    @classmethod
    def from_settings(cls, settings: PatternSettings) -> "EmaPullbackDetector":
        """Build a detector whose threshold resolves from `PatternSettings`."""
        return cls(max_distance_pct=settings.ema_pullback_max_distance_pct)

    def detect(self, context: PatternContext) -> PatternMatch | None:
        """Fire if EMA9 > EMA20 (uptrend) and price sits within `max_distance_pct` of EMA9."""
        if context.price is None or context.indicators is None:
            return None
        ema9, ema20 = context.indicators.ema9, context.indicators.ema20
        if ema9 is None or ema20 is None or ema9 <= 0:
            return None

        if ema9 <= ema20:
            return None

        distance_pct = abs(context.price - ema9) / ema9 * 100
        if distance_pct > self._max_distance_pct:
            return None

        return PatternMatch(
            symbol=context.symbol,
            pattern_name=self.name,
            confidence=min(100.0, 80.0 - distance_pct * 10),
            reasons=[
                "EMA9 above EMA20 (uptrend)",
                f"Price within {distance_pct:.2f}% of EMA9 ({ema9:.2f})",
            ],
            timestamp=context.timestamp,
        )
