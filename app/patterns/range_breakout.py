from app.config.settings import PatternSettings
from app.patterns.base import PatternDetector
from app.patterns.context import PatternContext
from app.patterns.models import PatternMatch


class RangeBreakoutDetector(PatternDetector):
    """Today's close clears the highest high of the preceding `lookback` bars -- a
    breakout above a trailing range.

    Consolidated in from `app.scanner.pattern_engine`'s original, now-retired
    monolithic implementation, with identical firing logic. Unlike the original
    (a bare boolean), `confidence` scales with how far the close broke out, and
    `reasons` names the actual range level -- the explainability the rest of
    `app.patterns` already had.
    """

    name = "range_breakout"

    def __init__(self, *, lookback: int = 10) -> None:
        self._lookback = lookback

    @classmethod
    def from_settings(cls, settings: PatternSettings) -> "RangeBreakoutDetector":
        """Build a detector whose lookback resolves from `PatternSettings`."""
        return cls(lookback=settings.range_breakout_lookback)

    def detect(self, context: PatternContext) -> PatternMatch | None:
        """Fire if today's close is above the preceding `lookback` bars' highest high."""
        window = context.bars[-(self._lookback + 1) :]
        if len(window) < 2:
            return None

        *history, today = window
        range_high = max(bar.high for bar in history)
        if today.close <= range_high or range_high <= 0:
            return None

        breakout_pct = (today.close - range_high) / range_high * 100
        return PatternMatch(
            symbol=context.symbol,
            pattern_name=self.name,
            confidence=min(100.0, 60.0 + breakout_pct),
            reasons=[
                f"Close broke out {breakout_pct:.2f}% above the "
                f"{len(history)}-bar range high ({range_high:.2f})"
            ],
            timestamp=context.timestamp,
        )
