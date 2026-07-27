from app.config.settings import PatternSettings
from app.patterns.base import PatternDetector
from app.patterns.context import PatternContext
from app.patterns.models import PatternMatch


class BullFlagDetector(PatternDetector):
    """A sharp prior rally (the pole) followed by a tight, shallow consolidation (the
    flag) -- the classic continuation setup.

    An intentionally simple v1 heuristic (not tuned/backtested): the last
    `pole_bars + flag_bars` bars split into a pole (must gain at least
    `min_pole_gain_pct`) and a flag (must stay within `max_flag_range_pct` of its own
    starting price). Independent of `app.scanner.pattern_engine.PatternEngine`'s own
    bull-flag check -- deliberately not imported/shared, so `app.patterns` stays a leaf
    package that doesn't depend on `app.scanner`.
    """

    name = "bull_flag"

    def __init__(
        self,
        *,
        pole_bars: int = 5,
        flag_bars: int = 3,
        min_pole_gain_pct: float = 15.0,
        max_flag_range_pct: float = 5.0,
    ) -> None:
        self._pole_bars = pole_bars
        self._flag_bars = flag_bars
        self._min_pole_gain_pct = min_pole_gain_pct
        self._max_flag_range_pct = max_flag_range_pct

    @classmethod
    def from_settings(cls, settings: PatternSettings) -> "BullFlagDetector":
        """Build a detector whose thresholds resolve from `PatternSettings`."""
        return cls(
            pole_bars=settings.bull_flag_pole_bars,
            flag_bars=settings.bull_flag_flag_bars,
            min_pole_gain_pct=settings.bull_flag_min_pole_gain_pct,
            max_flag_range_pct=settings.bull_flag_max_flag_range_pct,
        )

    def detect(self, context: PatternContext) -> PatternMatch | None:
        """Fire if the recent bars split into a qualifying pole + tight flag."""
        needed = self._pole_bars + self._flag_bars
        if len(context.bars) < needed:
            return None

        window = context.bars[-needed:]
        pole, flag = window[: self._pole_bars], window[self._pole_bars :]

        pole_gain_pct = (pole[-1].close - pole[0].close) / pole[0].close * 100
        if pole_gain_pct < self._min_pole_gain_pct:
            return None

        flag_high = max(bar.high for bar in flag)
        flag_low = min(bar.low for bar in flag)
        flag_range_pct = (flag_high - flag_low) / flag[0].close * 100
        if flag_range_pct > self._max_flag_range_pct:
            return None

        return PatternMatch(
            symbol=context.symbol,
            pattern_name=self.name,
            confidence=min(100.0, 50.0 + pole_gain_pct),
            reasons=[
                f"Pole gained {pole_gain_pct:.1f}% over {self._pole_bars} bars",
                f"Flag held within {flag_range_pct:.1f}% range over {self._flag_bars} bars",
            ],
            timestamp=context.timestamp,
        )
