from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.patterns.models import PatternMatch


class StrategyJournalEntry(BaseModel):
    """One archived strategy-evaluation round --
    `TradeJournal.record_strategy_evaluation()`'s unit of record, alongside
    `JournalEntry`'s per-decision record.

    `selected_strategy` is the top-ranked `StrategyEvaluation.strategy_name` (`None`
    if no strategy matched at all -- distinct from "matched but ranked last").
    `rejected_strategies` is every other matching strategy's name, in the same ranked
    order `StrategyEngine.evaluate()` returned. `ranking` is the complete ordered list
    (selected first, then every rejected name) -- kept as its own field so both "what
    won" and "the full order" are each one unambiguous field, not one reconstructed
    from the other. `reasons`/`warnings` are every evaluation's own reasons/warnings,
    each prefixed with `[strategy_name]` so nothing from any candidate (selected or
    rejected) is lost.
    """

    model_config = ConfigDict(frozen=True)

    timestamp: datetime
    ticker: str
    research_profile: str
    pattern_matches: list[PatternMatch] = Field(default_factory=list)
    selected_strategy: str | None
    rejected_strategies: list[str] = Field(default_factory=list)
    ranking: list[str] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
