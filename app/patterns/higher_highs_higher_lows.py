from app.config.settings import PatternSettings
from app.patterns.base import PatternDetector
from app.patterns.context import PatternContext
from app.patterns.models import PatternMatch


class HigherHighsHigherLowsDetector(PatternDetector):
    """`window` consecutive bars of both rising highs and rising lows -- an uptrend
    structure check.

    Consolidated in from `app.scanner.pattern_engine`'s original, now-retired
    monolithic implementation. That implementation fixed the window at 3 bars with no
    config knob at all; `window` is now configurable (via `PatternSettings`) with 3 as
    its default, so the one truly hardcoded constant in the original is gone.
    `confidence` is a flat placeholder (presence/absence, not a scored probability).
    """

    name = "higher_highs_higher_lows"

    def __init__(self, *, window: int = 3) -> None:
        self._window = window

    @classmethod
    def from_settings(cls, settings: PatternSettings) -> "HigherHighsHigherLowsDetector":
        """Build a detector whose window size resolves from `PatternSettings`."""
        return cls(window=settings.higher_highs_higher_lows_window)

    def detect(self, context: PatternContext) -> PatternMatch | None:
        """Fire if the last `window` bars show both rising highs and rising lows."""
        recent = context.bars[-self._window :]
        if len(recent) < self._window:
            return None

        highs = [bar.high for bar in recent]
        lows = [bar.low for bar in recent]
        if highs != sorted(highs) or len(set(highs)) != len(highs):
            return None
        if lows != sorted(lows) or len(set(lows)) != len(lows):
            return None

        return PatternMatch(
            symbol=context.symbol,
            pattern_name=self.name,
            confidence=60.0,
            reasons=[f"{self._window} consecutive bars of higher highs and higher lows"],
            timestamp=context.timestamp,
        )
