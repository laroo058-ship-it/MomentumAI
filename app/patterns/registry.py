from app.config.settings import PatternSettings, get_settings
from app.patterns.abcd import AbcdDetector
from app.patterns.base import PatternDetector
from app.patterns.bull_flag import BullFlagDetector
from app.patterns.context import PatternContext
from app.patterns.ema_pullback import EmaPullbackDetector
from app.patterns.flat_top_breakout import FlatTopBreakoutDetector
from app.patterns.gap_go import GapAndGoDetector
from app.patterns.high_tight_flag import HighTightFlagDetector
from app.patterns.higher_highs_higher_lows import HigherHighsHigherLowsDetector
from app.patterns.models import PatternMatch
from app.patterns.new_high import NewHighDetector
from app.patterns.orb import OpeningRangeBreakoutDetector
from app.patterns.range_breakout import RangeBreakoutDetector
from app.patterns.vwap_bounce import VwapBounceDetector


class PatternRegistry:
    """Holds the set of registered `PatternDetector`s and runs them against a context.

    Patterns are loaded through `register()`, not hardcoded conditionals -- adding a new
    detector never requires touching `PatternEngine` or this class, only registering an
    instance. Registration is by `detector.name`; registering a second detector under an
    already-used name replaces the first (last registration wins), matching a plain
    `dict`'s semantics rather than raising.
    """

    def __init__(self) -> None:
        self._detectors: dict[str, PatternDetector] = {}

    def register(self, detector: PatternDetector) -> None:
        """Register `detector` under its `name`, replacing any prior detector with
        that name."""
        self._detectors[detector.name] = detector

    def unregister(self, name: str) -> None:
        """Remove the detector registered as `name`, if any (no-op otherwise)."""
        self._detectors.pop(name, None)

    def get(self, name: str) -> PatternDetector | None:
        """Return the detector registered as `name`, or `None` if there isn't one."""
        return self._detectors.get(name)

    def all(self) -> list[PatternDetector]:
        """Every registered detector, in registration order."""
        return list(self._detectors.values())

    def evaluate(self, context: PatternContext) -> list[PatternMatch]:
        """Run every registered detector against `context`, returning every
        `PatternMatch` that fired (detectors that don't match contribute nothing)."""
        matches = []
        for detector in self._detectors.values():
            match = detector.detect(context)
            if match is not None:
                matches.append(match)
        return matches


def build_pattern_registry(settings: PatternSettings | None = None) -> PatternRegistry:
    """Build a `PatternRegistry` with the full pattern library registered, with
    thresholds resolved from `settings` (defaults to `get_settings().patterns`).

    The one place that knows about all 11 detectors -- `PatternEngine` itself doesn't,
    and adding a 12th detector means adding one line here, not touching the engine or
    registry classes. `NewHighDetector`/`HigherHighsHigherLowsDetector`/
    `RangeBreakoutDetector` were consolidated in from the scanner's own, now-retired
    pattern tagging (see `app.scanner.pattern_engine.PatternTaggingStage`) -- `bull_flag`
    existed in both and only needed one detector, registered once, here.
    """
    resolved = settings if settings is not None else get_settings().patterns
    registry = PatternRegistry()
    for detector in (
        NewHighDetector.from_settings(resolved),
        HigherHighsHigherLowsDetector.from_settings(resolved),
        RangeBreakoutDetector.from_settings(resolved),
        BullFlagDetector.from_settings(resolved),
        OpeningRangeBreakoutDetector.from_settings(resolved),
        VwapBounceDetector.from_settings(resolved),
        GapAndGoDetector.from_settings(resolved),
        EmaPullbackDetector.from_settings(resolved),
        HighTightFlagDetector.from_settings(resolved),
        FlatTopBreakoutDetector.from_settings(resolved),
        AbcdDetector.from_settings(resolved),
    ):
        registry.register(detector)
    return registry
