from app.config.settings import PatternSettings
from app.patterns.base import PatternDetector
from app.patterns.context import PatternContext
from app.patterns.models import PatternMatch


class AbcdDetector(PatternDetector):
    """A simplified four-point swing structure: a swing low (A), a swing high (B), a
    Fibonacci-zone retracement low (C), and a projected move from C (D, the current
    price) roughly the same size as the A-B leg.

    Deliberately simplified swing detection for a v1 heuristic: splits the lookback
    window into three equal thirds and takes A/B/C as the extreme low/high/low of each
    third in turn, rather than a general-purpose pivot detector. `D` is always
    `context.price` -- this detector asks "does *now* complete an ABCD", not "did one
    complete recently."
    """

    name = "abcd"

    def __init__(
        self,
        *,
        swing_window: int = 10,
        min_retracement_pct: float = 38.2,
        max_retracement_pct: float = 78.6,
        projection_tolerance_pct: float = 15.0,
    ) -> None:
        self._swing_window = swing_window
        self._min_retracement_pct = min_retracement_pct
        self._max_retracement_pct = max_retracement_pct
        self._projection_tolerance_pct = projection_tolerance_pct

    @classmethod
    def from_settings(cls, settings: PatternSettings) -> "AbcdDetector":
        """Build a detector whose thresholds resolve from `PatternSettings`."""
        return cls(
            swing_window=settings.abcd_swing_window,
            min_retracement_pct=settings.abcd_min_retracement_pct,
            max_retracement_pct=settings.abcd_max_retracement_pct,
            projection_tolerance_pct=settings.abcd_projection_tolerance_pct,
        )

    def detect(self, context: PatternContext) -> PatternMatch | None:
        """Fire if the last three swing segments plus the current price form an ABCD."""
        needed = self._swing_window * 3
        if context.price is None or len(context.bars) < needed:
            return None

        window = context.bars[-needed:]
        first, second, third = (
            window[: self._swing_window],
            window[self._swing_window : self._swing_window * 2],
            window[self._swing_window * 2 :],
        )

        point_a = min(bar.low for bar in first)
        point_b = max(bar.high for bar in second)
        point_c = min(bar.low for bar in third)

        ab_move = point_b - point_a
        if ab_move <= 0:
            return None

        retracement_pct = (point_b - point_c) / ab_move * 100
        if not (self._min_retracement_pct <= retracement_pct <= self._max_retracement_pct):
            return None

        cd_move = context.price - point_c
        if cd_move <= 0:
            return None

        projection_error_pct = abs(cd_move / ab_move - 1.0) * 100
        if projection_error_pct > self._projection_tolerance_pct:
            return None

        return PatternMatch(
            symbol=context.symbol,
            pattern_name=self.name,
            confidence=min(100.0, 90.0 - projection_error_pct),
            reasons=[
                f"B-C retraced {retracement_pct:.1f}% of the A-B leg "
                f"({self._min_retracement_pct:.0f}-{self._max_retracement_pct:.0f}% zone)",
                f"C-D projects the A-B leg within {projection_error_pct:.1f}% tolerance",
            ],
            timestamp=context.timestamp,
        )
