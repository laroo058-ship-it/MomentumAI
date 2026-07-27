from app.config.settings import PatternSettings
from app.patterns.base import PatternDetector
from app.patterns.context import PatternContext
from app.patterns.models import PatternMatch


class HighTightFlagDetector(PatternDetector):
    """An extreme, fast prior rally (far larger than `BullFlagDetector`'s pole) followed
    by a brief, loose consolidation -- the rare, high-momentum continuation setup.

    Same pole/flag shape as `BullFlagDetector`, but with a much higher gain bar and a
    looser flag tolerance, over a longer lookback (weeks, not days) -- kept as a
    separate detector rather than a parameterization of `BullFlagDetector` so each
    pattern's identity/config stays independent.
    """

    name = "high_tight_flag"

    def __init__(
        self,
        *,
        pole_bars: int = 20,
        flag_bars: int = 10,
        min_pole_gain_pct: float = 100.0,
        max_flag_range_pct: float = 25.0,
    ) -> None:
        self._pole_bars = pole_bars
        self._flag_bars = flag_bars
        self._min_pole_gain_pct = min_pole_gain_pct
        self._max_flag_range_pct = max_flag_range_pct

    @classmethod
    def from_settings(cls, settings: PatternSettings) -> "HighTightFlagDetector":
        """Build a detector whose thresholds resolve from `PatternSettings`."""
        return cls(
            pole_bars=settings.high_tight_flag_pole_bars,
            flag_bars=settings.high_tight_flag_flag_bars,
            min_pole_gain_pct=settings.high_tight_flag_min_pole_gain_pct,
            max_flag_range_pct=settings.high_tight_flag_max_flag_range_pct,
        )

    def detect(self, context: PatternContext) -> PatternMatch | None:
        """Fire if the recent bars split into an extreme pole + a loose flag."""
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
            confidence=min(100.0, 40.0 + pole_gain_pct / 4),
            reasons=[
                f"Pole gained {pole_gain_pct:.1f}% over {self._pole_bars} bars",
                f"Flag held within {flag_range_pct:.1f}% range over {self._flag_bars} bars",
            ],
            timestamp=context.timestamp,
        )
