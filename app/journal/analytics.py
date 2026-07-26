"""Typed models only, in preparation for a future analytics sprint (Sprint 6's Part 9
asks for these shapes now, while the Strategy Evaluation Engine's data is fresh, but
explicitly not the math to fill them in -- no statistics are computed here, same as
`app.analytics`'s existing Sprint 11 placeholders). A future sprint's `compute_*()`
functions -- mirroring `app.journal.statistics.compute_statistics()`'s exact
convention -- will build these from `TradeJournal.all_entries()`/
`all_strategy_entries()` once realized outcomes exist to aggregate (Paper Trading/
Backtester, Sprints 8/10, don't exist yet -- see `StrategyPerformance`'s docstring).
"""

from pydantic import BaseModel, ConfigDict


class StrategyStatistics(BaseModel):
    """Aggregate stats for one strategy across every journaled round it appeared in,
    selected or rejected -- shape only, no computation yet."""

    model_config = ConfigDict(frozen=True)

    strategy_name: str
    times_evaluated: int
    times_selected: int
    times_rejected: int
    average_suitability: float
    average_confidence: float


class StrategyPerformance(BaseModel):
    """A strategy's realized outcomes -- shape only. There's no realized P&L to
    aggregate yet (Paper Trading/Backtester, Sprints 8/10, don't exist), the same
    caveat `JournalStatistics` already documents."""

    model_config = ConfigDict(frozen=True)

    strategy_name: str
    trades_taken: int
    wins: int
    losses: int
    average_expected_r: float | None


class StrategyComparison(BaseModel):
    """Two strategies' `StrategyStatistics`/`StrategyPerformance` side by side --
    shape only, no comparison logic yet."""

    model_config = ConfigDict(frozen=True)

    strategy_a: StrategyStatistics
    strategy_b: StrategyStatistics
    performance_a: StrategyPerformance | None = None
    performance_b: StrategyPerformance | None = None


class ProfileComparison(BaseModel):
    """Two `ResearchProfile`s' journaled outcomes side by side -- shape only. Compares
    what each profile's screening produced; never implies one profile is a better
    trading style than the other (see `docs/CORE_SPEC.md`'s Configuration
    Philosophy)."""

    model_config = ConfigDict(frozen=True)

    profile_a: str
    profile_b: str
    entries_a: int
    entries_b: int
    average_confidence_a: float
    average_confidence_b: float


class PatternPerformance(BaseModel):
    """One pattern's realized outcomes across every journaled entry it appeared in --
    shape only, no computation yet, same realized-P&L caveat as
    `StrategyPerformance`."""

    model_config = ConfigDict(frozen=True)

    pattern_name: str
    times_matched: int
    average_pattern_confidence: float
    trades_taken: int
    wins: int
    losses: int
