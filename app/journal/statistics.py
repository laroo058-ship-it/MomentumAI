from pydantic import BaseModel, ConfigDict, Field

from app.journal.trade import JournalEntry, JournalStatus


class JournalStatistics(BaseModel):
    """Aggregate stats over a set of `JournalEntry` records.

    Summarizes *decisions made*, not outcomes -- there's no realized P&L to aggregate
    yet (Paper Trading/Backtester, Sprints 8/10, don't exist), so this is closer to
    `WatchlistHistory` than to a performance report. Revisit once entries can carry a
    realized result. `regime_counts`/`strategy_counts` follow the same typed-dict
    convention as `RegimeResult.metrics` (`app/core/schemas/regime.py`).
    """

    model_config = ConfigDict(frozen=True)

    total_entries: int
    planned_count: int
    no_trade_count: int
    average_confidence: float
    average_score: float
    regime_counts: dict[str, int] = Field(default_factory=dict)
    strategy_counts: dict[str, int] = Field(default_factory=dict)


def compute_statistics(entries: list[JournalEntry]) -> JournalStatistics:
    """Aggregate a list of `JournalEntry` records into one `JournalStatistics`."""
    if not entries:
        return JournalStatistics(
            total_entries=0,
            planned_count=0,
            no_trade_count=0,
            average_confidence=0.0,
            average_score=0.0,
        )

    planned_count = sum(1 for entry in entries if entry.status is JournalStatus.PLANNED)

    regime_counts: dict[str, int] = {}
    strategy_counts: dict[str, int] = {}
    for entry in entries:
        regime_counts[entry.market_regime.value] = (
            regime_counts.get(entry.market_regime.value, 0) + 1
        )
        strategy_counts[entry.strategy] = strategy_counts.get(entry.strategy, 0) + 1

    return JournalStatistics(
        total_entries=len(entries),
        planned_count=planned_count,
        no_trade_count=len(entries) - planned_count,
        average_confidence=sum(entry.confidence for entry in entries) / len(entries),
        average_score=sum(entry.score for entry in entries) / len(entries),
        regime_counts=regime_counts,
        strategy_counts=strategy_counts,
    )
