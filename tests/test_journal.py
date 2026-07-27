from datetime import datetime

from app.core.schemas.regime import RegimeType
from app.journal.journal import TradeJournal
from app.journal.trade import JournalStatus
from app.strategy.bull_flag import BullFlagStrategy
from app.strategy.engine import StrategyEngine
from app.strategy.gap_and_go import GapAndGoStrategy
from app.strategy.registry import StrategyRegistry
from tests.conftest import (
    make_confidence_result,
    make_decision_record,
    make_indicator_snapshot,
    make_pattern_match,
    make_strategy_context,
)

NOW = datetime(2026, 7, 23, 10, 0)


def test_record_builds_a_planned_entry_from_a_decision_record() -> None:
    journal = TradeJournal()
    decision = make_decision_record(
        symbol="AAPL",
        strategy="MomentumWindowStrategy",
        confidence=80.0,
        market_regime=RegimeType.BULL,
        entry=10.0,
        stop=9.7,
        reasons=["Gap > 30%"],
        timestamp=NOW,
    )
    confidence = make_confidence_result(score=95.0, confidence=80.0)
    indicators = make_indicator_snapshot(vwap=9.5)

    entry = journal.record(decision, confidence, indicators)

    assert entry.ticker == "AAPL"
    assert entry.strategy == "MomentumWindowStrategy"
    assert entry.confidence == 80.0
    assert entry.score == 95.0  # from ConfidenceResult, not DecisionRecord
    assert entry.market_regime is RegimeType.BULL
    assert entry.entry == 10.0
    assert entry.stop == 9.7
    assert entry.indicators is indicators
    assert entry.reasons == ["Gap > 30%"]
    assert entry.status is JournalStatus.PLANNED
    assert entry.timestamp == NOW
    assert journal.all_entries() == [entry]


def test_record_builds_a_no_trade_entry_when_decision_has_no_entry() -> None:
    journal = TradeJournal()
    decision = make_decision_record(entry=None, stop=None, warnings=["Bearish regime"])

    entry = journal.record(decision, make_confidence_result(), make_indicator_snapshot())

    assert entry.status is JournalStatus.NO_TRADE
    assert entry.entry is None
    assert entry.stop is None


def test_record_appends_rather_than_overwrites() -> None:
    journal = TradeJournal()
    journal.record(
        make_decision_record(symbol="AAPL"), make_confidence_result(), make_indicator_snapshot()
    )
    journal.record(
        make_decision_record(symbol="TSLA"), make_confidence_result(), make_indicator_snapshot()
    )

    assert [entry.ticker for entry in journal.all_entries()] == ["AAPL", "TSLA"]


def test_search_filters_by_ticker() -> None:
    journal = TradeJournal()
    journal.record(
        make_decision_record(symbol="AAPL"), make_confidence_result(), make_indicator_snapshot()
    )
    journal.record(
        make_decision_record(symbol="TSLA"), make_confidence_result(), make_indicator_snapshot()
    )

    results = journal.search(ticker="TSLA")

    assert [entry.ticker for entry in results] == ["TSLA"]


def test_search_filters_by_status() -> None:
    journal = TradeJournal()
    journal.record(
        make_decision_record(symbol="AAPL", entry=10.0, stop=9.7),
        make_confidence_result(),
        make_indicator_snapshot(),
    )
    journal.record(
        make_decision_record(symbol="TSLA", entry=None, stop=None),
        make_confidence_result(),
        make_indicator_snapshot(),
    )

    planned = journal.search(status=JournalStatus.PLANNED)
    no_trade = journal.search(status=JournalStatus.NO_TRADE)

    assert [entry.ticker for entry in planned] == ["AAPL"]
    assert [entry.ticker for entry in no_trade] == ["TSLA"]


def test_search_filters_by_market_regime_strategy_and_min_confidence() -> None:
    journal = TradeJournal()
    journal.record(
        make_decision_record(
            symbol="AAPL", market_regime=RegimeType.BULL, strategy="A", confidence=90.0
        ),
        make_confidence_result(),
        make_indicator_snapshot(),
    )
    journal.record(
        make_decision_record(
            symbol="TSLA", market_regime=RegimeType.BEAR, strategy="B", confidence=40.0
        ),
        make_confidence_result(),
        make_indicator_snapshot(),
    )

    assert [e.ticker for e in journal.search(market_regime=RegimeType.BULL)] == ["AAPL"]
    assert [e.ticker for e in journal.search(strategy="B")] == ["TSLA"]
    assert [e.ticker for e in journal.search(min_confidence=50.0)] == ["AAPL"]


def test_search_with_no_filters_returns_everything() -> None:
    journal = TradeJournal()
    journal.record(
        make_decision_record(symbol="AAPL"), make_confidence_result(), make_indicator_snapshot()
    )

    assert len(journal.search()) == 1


def test_statistics_delegates_to_compute_statistics() -> None:
    journal = TradeJournal()
    journal.record(
        make_decision_record(symbol="AAPL", confidence=100.0),
        make_confidence_result(score=100.0),
        make_indicator_snapshot(),
    )

    stats = journal.statistics()

    assert stats.total_entries == 1
    assert stats.average_confidence == 100.0


def test_save_and_load_roundtrip(tmp_path) -> None:
    journal = TradeJournal()
    journal.record(
        make_decision_record(symbol="AAPL", reasons=["Gap > 30%"]),
        make_confidence_result(score=95.0),
        make_indicator_snapshot(vwap=9.5, ema9=10.1),
    )
    journal.record(
        make_decision_record(symbol="TSLA", entry=None, stop=None),
        make_confidence_result(confidence=30.0),
        make_indicator_snapshot(),
    )
    path = tmp_path / "journal.jsonl"

    journal.save(path)
    assert path.exists()

    reloaded = TradeJournal()
    reloaded.load(path)

    assert [e.ticker for e in reloaded.all_entries()] == ["AAPL", "TSLA"]
    assert reloaded.all_entries()[0].reasons == ["Gap > 30%"]
    assert reloaded.all_entries()[0].indicators.vwap == 9.5
    assert reloaded.all_entries()[1].status is JournalStatus.NO_TRADE


def test_load_replaces_existing_in_memory_entries(tmp_path) -> None:
    journal = TradeJournal()
    journal.record(
        make_decision_record(symbol="AAPL"), make_confidence_result(), make_indicator_snapshot()
    )
    path = tmp_path / "journal.jsonl"
    journal.save(path)

    other = TradeJournal()
    other.record(
        make_decision_record(symbol="OLD"), make_confidence_result(), make_indicator_snapshot()
    )
    other.load(path)

    assert [e.ticker for e in other.all_entries()] == ["AAPL"]


def test_constructor_seeds_entries() -> None:
    journal = TradeJournal()
    entry = journal.record(
        make_decision_record(symbol="AAPL"), make_confidence_result(), make_indicator_snapshot()
    )

    seeded = TradeJournal(entries=[entry])

    assert seeded.all_entries() == [entry]


def _engine_with_gap_and_bull_flag() -> StrategyEngine:
    registry = StrategyRegistry()
    registry.register(GapAndGoStrategy())
    registry.register(BullFlagStrategy())
    return StrategyEngine(registry)


def test_record_strategy_evaluation_captures_selected_and_rejected() -> None:
    journal = TradeJournal()
    context = make_strategy_context(
        pattern_matches=[
            make_pattern_match(pattern_name="bull_flag", confidence=95.0),
            make_pattern_match(pattern_name="gap_and_go", confidence=60.0),
        ],
        timestamp=NOW,
    )
    ranked = _engine_with_gap_and_bull_flag().evaluate(context)

    entry = journal.record_strategy_evaluation(ranked, context)

    assert entry.selected_strategy == "bull_flag"
    assert entry.rejected_strategies == ["gap_and_go"]
    assert entry.ranking == ["bull_flag", "gap_and_go"]
    assert entry.ticker == context.decision.symbol
    assert entry.research_profile == context.research_profile.name
    assert entry.timestamp == NOW
    assert journal.all_strategy_entries() == [entry]


def test_record_strategy_evaluation_with_no_matches_selects_none() -> None:
    journal = TradeJournal()
    context = make_strategy_context(pattern_matches=[])
    ranked = _engine_with_gap_and_bull_flag().evaluate(context)

    entry = journal.record_strategy_evaluation(ranked, context)

    assert entry.selected_strategy is None
    assert entry.rejected_strategies == []
    assert entry.ranking == []


def test_record_strategy_evaluation_prefixes_reasons_and_warnings_by_strategy() -> None:
    journal = TradeJournal()
    context = make_strategy_context(
        pattern_matches=[make_pattern_match(pattern_name="bull_flag", confidence=95.0)]
    )
    ranked = _engine_with_gap_and_bull_flag().evaluate(context)

    entry = journal.record_strategy_evaluation(ranked, context)

    assert all(reason.startswith("[bull_flag]") for reason in entry.reasons)


def test_save_and_load_strategy_entries_roundtrip(tmp_path) -> None:
    journal = TradeJournal()
    context = make_strategy_context(
        pattern_matches=[make_pattern_match(pattern_name="gap_and_go", confidence=80.0)]
    )
    ranked = _engine_with_gap_and_bull_flag().evaluate(context)
    journal.record_strategy_evaluation(ranked, context)
    path = tmp_path / "strategy_journal.jsonl"

    journal.save_strategy_entries(path)
    assert path.exists()

    reloaded = TradeJournal()
    reloaded.load_strategy_entries(path)

    assert [e.selected_strategy for e in reloaded.all_strategy_entries()] == ["gap_and_go"]


def test_constructor_seeds_strategy_entries() -> None:
    journal = TradeJournal()
    context = make_strategy_context(
        pattern_matches=[make_pattern_match(pattern_name="gap_and_go", confidence=80.0)]
    )
    ranked = _engine_with_gap_and_bull_flag().evaluate(context)
    entry = journal.record_strategy_evaluation(ranked, context)

    seeded = TradeJournal(strategy_entries=[entry])

    assert seeded.all_strategy_entries() == [entry]
