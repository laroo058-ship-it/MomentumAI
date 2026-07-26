from datetime import datetime

from app.journal.strategy_entry import StrategyJournalEntry


def test_constructs_with_selected_and_rejected() -> None:
    entry = StrategyJournalEntry(
        timestamp=datetime(2026, 7, 23, 10, 0),
        ticker="AAPL",
        research_profile="default",
        pattern_matches=[],
        selected_strategy="bull_flag",
        rejected_strategies=["gap_and_go"],
        ranking=["bull_flag", "gap_and_go"],
        reasons=["[bull_flag] Matches bull_flag pattern"],
        warnings=[],
    )

    assert entry.selected_strategy == "bull_flag"
    assert entry.rejected_strategies == ["gap_and_go"]
    assert entry.ranking == ["bull_flag", "gap_and_go"]


def test_selected_strategy_may_be_none() -> None:
    entry = StrategyJournalEntry(
        timestamp=datetime(2026, 7, 23, 10, 0),
        ticker="AAPL",
        research_profile="default",
        selected_strategy=None,
    )

    assert entry.selected_strategy is None
    assert entry.rejected_strategies == []
    assert entry.ranking == []
