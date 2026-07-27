from datetime import UTC, datetime

from app.core.pipeline import Stage
from app.core.schemas.scanner import PatternType, ScanCandidate
from app.patterns import PatternContext, PatternEngine
from app.patterns.base import PatternDetector
from app.patterns.bull_flag import BullFlagDetector
from app.patterns.higher_highs_higher_lows import HigherHighsHigherLowsDetector
from app.patterns.new_high import NewHighDetector
from app.patterns.range_breakout import RangeBreakoutDetector
from app.patterns.registry import PatternRegistry


class PatternTaggingStage(Stage[ScanCandidate, ScanCandidate]):
    """Tags candidates with chart patterns for the scanner pipeline, by delegating to
    `app.patterns`' detectors -- this Stage is an adapter between the pipeline's
    `ScanCandidate`/`PatternType` contract and the pattern subsystem's own
    `PatternContext`/`PatternMatch` types, not a second independent implementation of
    any pattern's detection logic. (It used to be one, named `PatternEngine`; see
    docs/ROADMAP.md's Pattern Subsystem Consolidation section.)

    Only the four detectors with a `PatternType` equivalent run here -- `new_high`,
    `higher_highs_higher_lows`, `range_breakout`, `bull_flag`. The rest of
    `app.patterns`' library (ORB, VWAP Bounce, Gap and Go, EMA Pullback, High Tight
    Flag, Flat Top Breakout, ABCD) need `indicators`/`intraday_bars` this Stage doesn't
    build, and don't have a `ScanCandidate.patterns`-typed slot to land in yet --
    research-only for now, deliberately, not migrated here.

    A transparent v1 heuristic, not a tuned/backtested model, same as ever. Reads
    `candidate.bars` (already fetched by `MarketDataStage`); doesn't call any provider
    itself.
    """

    name = "pattern_engine"

    def __init__(
        self,
        *,
        high_lookback: int = 20,
        range_lookback: int = 10,
        higher_highs_higher_lows_window: int = 3,
        pole_bars: int = 5,
        flag_bars: int = 3,
        min_pole_gain_pct: float = 15.0,
        max_flag_range_pct: float = 5.0,
    ) -> None:
        registry = PatternRegistry()
        detectors: tuple[PatternDetector, ...] = (
            NewHighDetector(lookback=high_lookback),
            HigherHighsHigherLowsDetector(window=higher_highs_higher_lows_window),
            RangeBreakoutDetector(lookback=range_lookback),
            BullFlagDetector(
                pole_bars=pole_bars,
                flag_bars=flag_bars,
                min_pole_gain_pct=min_pole_gain_pct,
                max_flag_range_pct=max_flag_range_pct,
            ),
        )
        for detector in detectors:
            registry.register(detector)
        self._engine = PatternEngine(registry)

    def apply(self, candidates: list[ScanCandidate]) -> list[ScanCandidate]:
        """Tag each candidate with whatever chart patterns `candidate.bars` matches."""
        return [
            candidate.model_copy(update={"patterns": self._detect(candidate)})
            for candidate in candidates
        ]

    def _detect(self, candidate: ScanCandidate) -> list[PatternType]:
        # `timestamp` is required by `PatternContext` but discarded immediately below
        # (only `pattern_name` is read) -- it never affects this Stage's output, so
        # reading the wall clock here doesn't compromise determinism/replay-compatibility.
        context = PatternContext(
            symbol=candidate.symbol,
            bars=candidate.bars,
            price=candidate.price,
            timestamp=datetime.now(UTC),
        )
        return [PatternType(match.pattern_name) for match in self._engine.evaluate(context)]
