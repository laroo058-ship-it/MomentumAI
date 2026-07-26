from app.config.settings import PatternSettings
from app.patterns.base import PatternDetector
from app.patterns.context import PatternContext
from app.patterns.models import PatternMatch


class OpeningRangeBreakoutDetector(PatternDetector):
    """Price breaking above the high set in the first few minutes of the regular
    session -- reads the opening range from `context.indicators.opening_range`
    (computed by `app.indicators.opening_range.compute_opening_range`) rather than
    recomputing it, so this detector never duplicates that logic.
    """

    name = "opening_range_breakout"

    def __init__(self, *, min_breakout_pct: float = 0.0) -> None:
        self._min_breakout_pct = min_breakout_pct

    @classmethod
    def from_settings(cls, settings: PatternSettings) -> "OpeningRangeBreakoutDetector":
        """Build a detector whose threshold resolves from `PatternSettings`."""
        return cls(min_breakout_pct=settings.orb_min_breakout_pct)

    def detect(self, context: PatternContext) -> PatternMatch | None:
        """Fire if `context.price` clears the opening range high by `min_breakout_pct`."""
        if context.price is None or context.indicators is None:
            return None
        opening_range = context.indicators.opening_range
        if opening_range is None:
            return None

        breakout_pct = (context.price - opening_range.high) / opening_range.high * 100
        if breakout_pct < self._min_breakout_pct:
            return None

        return PatternMatch(
            symbol=context.symbol,
            pattern_name=self.name,
            confidence=min(100.0, 60.0 + breakout_pct * 5),
            reasons=[
                f"Price {breakout_pct:.2f}% above opening range high ({opening_range.high:.2f})"
            ],
            timestamp=context.timestamp,
        )
