from datetime import datetime

from app.core.schemas.regime import RegimeType
from app.journal.statistics import compute_statistics
from app.journal.trade import JournalEntry, JournalStatus
from tests.conftest import make_indicator_snapshot


def _entry(
    *,
    ticker: str = "AAPL",
    score: float = 80.0,
    confidence: float = 80.0,
    strategy: str = "MomentumWindowStrategy",
    market_regime: RegimeType = RegimeType.BULL,
    status: JournalStatus = JournalStatus.PLANNED,
) -> JournalEntry:
    return JournalEntry(
        timestamp=datetime(2026, 7, 23, 10, 0),
        ticker=ticker,
        score=score,
        confidence=confidence,
        strategy=strategy,
        market_regime=market_regime,
        entry=10.0 if status is JournalStatus.PLANNED else None,
        stop=9.7 if status is JournalStatus.PLANNED else None,
        indicators=make_indicator_snapshot(),
        status=status,
    )


def test_empty_entries_yield_zeroed_statistics() -> None:
    stats = compute_statistics([])
    assert stats.total_entries == 0
    assert stats.planned_count == 0
    assert stats.no_trade_count == 0
    assert stats.average_confidence == 0.0
    assert stats.average_score == 0.0
    assert stats.regime_counts == {}
    assert stats.strategy_counts == {}


def test_counts_planned_vs_no_trade() -> None:
    entries = [
        _entry(status=JournalStatus.PLANNED),
        _entry(status=JournalStatus.PLANNED),
        _entry(status=JournalStatus.NO_TRADE),
    ]
    stats = compute_statistics(entries)
    assert stats.total_entries == 3
    assert stats.planned_count == 2
    assert stats.no_trade_count == 1


def test_averages_confidence_and_score() -> None:
    entries = [
        _entry(score=60.0, confidence=60.0),
        _entry(score=100.0, confidence=100.0),
    ]
    stats = compute_statistics(entries)
    assert stats.average_confidence == 80.0
    assert stats.average_score == 80.0


def test_regime_and_strategy_counts() -> None:
    entries = [
        _entry(market_regime=RegimeType.BULL, strategy="MomentumWindowStrategy"),
        _entry(market_regime=RegimeType.BULL, strategy="MomentumWindowStrategy"),
        _entry(market_regime=RegimeType.BEAR, strategy="OtherStrategy"),
    ]
    stats = compute_statistics(entries)
    assert stats.regime_counts == {"bull": 2, "bear": 1}
    assert stats.strategy_counts == {"MomentumWindowStrategy": 2, "OtherStrategy": 1}
