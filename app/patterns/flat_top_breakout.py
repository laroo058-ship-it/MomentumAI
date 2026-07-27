from app.config.settings import PatternSettings
from app.patterns.base import PatternDetector
from app.patterns.context import PatternContext
from app.patterns.models import PatternMatch


class FlatTopBreakoutDetector(PatternDetector):
    """Repeated highs at (roughly) the same level -- a flat resistance line -- followed
    by a breakout above it.

    "Flat" is a tolerance around the window's highest high, not an exact match: any bar
    whose high comes within `tolerance_pct` of the window max counts as a touch of that
    level.
    """

    name = "flat_top_breakout"

    def __init__(
        self, *, lookback: int = 20, tolerance_pct: float = 2.0, min_touches: int = 2
    ) -> None:
        self._lookback = lookback
        self._tolerance_pct = tolerance_pct
        self._min_touches = min_touches

    @classmethod
    def from_settings(cls, settings: PatternSettings) -> "FlatTopBreakoutDetector":
        """Build a detector whose thresholds resolve from `PatternSettings`."""
        return cls(
            lookback=settings.flat_top_lookback,
            tolerance_pct=settings.flat_top_tolerance_pct,
            min_touches=settings.flat_top_min_touches,
        )

    def detect(self, context: PatternContext) -> PatternMatch | None:
        """Fire if the recent range has a repeated flat-top level and price broke above it."""
        if context.price is None or len(context.bars) < self._lookback + 1:
            return None

        window = context.bars[-(self._lookback + 1) : -1]
        level = max(bar.high for bar in window)
        if level <= 0:
            return None

        touches = sum(
            1 for bar in window if (level - bar.high) / level * 100 <= self._tolerance_pct
        )
        if touches < self._min_touches:
            return None

        if context.price <= level:
            return None

        breakout_pct = (context.price - level) / level * 100
        return PatternMatch(
            symbol=context.symbol,
            pattern_name=self.name,
            confidence=min(100.0, 50.0 + touches * 10 + breakout_pct * 5),
            reasons=[
                f"{touches} touches of a flat resistance level near {level:.2f}",
                f"Price broke out {breakout_pct:.2f}% above that level",
            ],
            timestamp=context.timestamp,
        )
