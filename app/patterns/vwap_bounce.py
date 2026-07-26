from app.config.settings import PatternSettings
from app.patterns.base import PatternDetector
from app.patterns.context import PatternContext
from app.patterns.models import PatternMatch


class VwapBounceDetector(PatternDetector):
    """Price dipping to (or below) VWAP and then reclaiming it as support.

    Reads VWAP from `context.indicators.vwap` (computed by
    `app.core.indicator_math.compute_vwap`) rather than recomputing it. Looks for a
    recent `context.intraday_bars` low within `max_distance_pct` of VWAP (the dip),
    with `context.price` now back above VWAP (the bounce).
    """

    name = "vwap_bounce"

    def __init__(self, *, max_distance_pct: float = 1.0) -> None:
        self._max_distance_pct = max_distance_pct

    @classmethod
    def from_settings(cls, settings: PatternSettings) -> "VwapBounceDetector":
        """Build a detector whose threshold resolves from `PatternSettings`."""
        return cls(max_distance_pct=settings.vwap_bounce_max_distance_pct)

    def detect(self, context: PatternContext) -> PatternMatch | None:
        """Fire if a recent bar dipped near/below VWAP and price has since reclaimed it."""
        if context.price is None or context.indicators is None or not context.intraday_bars:
            return None
        vwap = context.indicators.vwap
        if vwap is None or vwap <= 0:
            return None

        if context.price <= vwap:
            return None

        dip_distances_pct = [(bar.low - vwap) / vwap * 100 for bar in context.intraday_bars]
        closest_dip_pct = min(dip_distances_pct)
        if closest_dip_pct > self._max_distance_pct:
            return None

        reclaim_pct = (context.price - vwap) / vwap * 100
        return PatternMatch(
            symbol=context.symbol,
            pattern_name=self.name,
            confidence=min(100.0, 55.0 + reclaim_pct * 10),
            reasons=[
                f"Dipped to {closest_dip_pct:.2f}% from VWAP ({vwap:.2f})",
                f"Reclaimed VWAP, now {reclaim_pct:.2f}% above it",
            ],
            timestamp=context.timestamp,
        )
