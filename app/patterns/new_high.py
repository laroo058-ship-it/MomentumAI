from app.config.settings import PatternSettings
from app.patterns.base import PatternDetector
from app.patterns.context import PatternContext
from app.patterns.models import PatternMatch


class NewHighDetector(PatternDetector):
    """The latest bar's high is the highest in the lookback window -- a new high.

    Consolidated in from `app.scanner.pattern_engine`'s original, now-retired
    monolithic implementation, with identical logic -- including the 2-bar minimum
    that implementation enforced once, at the top of its combined detection method;
    each detector now enforces its own minimum independently, since there's no shared
    top-level check anymore. `confidence` is a flat placeholder (this is a
    presence/absence check, not a scored probability, in either implementation).
    """

    name = "new_high"

    def __init__(self, *, lookback: int = 20) -> None:
        self._lookback = lookback

    @classmethod
    def from_settings(cls, settings: PatternSettings) -> "NewHighDetector":
        """Build a detector whose threshold resolves from `PatternSettings`."""
        return cls(lookback=settings.new_high_lookback)

    def detect(self, context: PatternContext) -> PatternMatch | None:
        """Fire if the latest bar's high is the highest of the lookback window."""
        if len(context.bars) < 2:
            return None

        window = context.bars[-self._lookback :]
        if window[-1].high < max(bar.high for bar in window):
            return None

        return PatternMatch(
            symbol=context.symbol,
            pattern_name=self.name,
            confidence=60.0,
            reasons=[f"Latest high is the highest of the last {len(window)} bar(s)"],
            timestamp=context.timestamp,
        )
