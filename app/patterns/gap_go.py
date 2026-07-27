from app.config.settings import PatternSettings
from app.patterns.base import PatternDetector
from app.patterns.context import PatternContext
from app.patterns.models import PatternMatch


class GapAndGoDetector(PatternDetector):
    """A strong overnight gap that's still holding above today's open, with little fade.

    Uses `context.bars` alone (yesterday's close, today's open) -- no VWAP/RVOL
    dependency, unlike the scanner's own gap scoring, so this stays a self-contained
    check of "did the gap hold" rather than "was the gap big and liquid."
    """

    name = "gap_and_go"

    def __init__(self, *, min_gap_pct: float = 10.0) -> None:
        self._min_gap_pct = min_gap_pct

    @classmethod
    def from_settings(cls, settings: PatternSettings) -> "GapAndGoDetector":
        """Build a detector whose threshold resolves from `PatternSettings`."""
        return cls(min_gap_pct=settings.gap_and_go_min_gap_pct)

    def detect(self, context: PatternContext) -> PatternMatch | None:
        """Fire if today gapped up at least `min_gap_pct` and price still holds the open."""
        if context.price is None or len(context.bars) < 2:
            return None

        previous_close = context.bars[-2].close
        today_open = context.bars[-1].open
        if previous_close <= 0:
            return None

        gap_pct = (today_open - previous_close) / previous_close * 100
        if gap_pct < self._min_gap_pct:
            return None

        if context.price < today_open:
            return None

        follow_through_pct = (context.price - today_open) / today_open * 100
        return PatternMatch(
            symbol=context.symbol,
            pattern_name=self.name,
            confidence=min(100.0, 50.0 + gap_pct),
            reasons=[
                f"Gapped up {gap_pct:.1f}% overnight",
                f"Holding {follow_through_pct:.1f}% above today's open, no fade below it",
            ],
            timestamp=context.timestamp,
        )
