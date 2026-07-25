from datetime import datetime

from app.core.schemas.market_data import StockQuote
from app.core.schemas.watchlist import WatchlistEntry, WatchlistIndicators
from app.watchlist.candidate import rank_candidates


def _entry(symbol: str, score: float) -> WatchlistEntry:
    return WatchlistEntry(
        symbol=symbol,
        quote=StockQuote(
            symbol=symbol, price=10.0, volume=1000, timestamp=datetime(2026, 7, 23, 10, 0)
        ),
        indicators=WatchlistIndicators(),
        score=score,
        timestamp=datetime(2026, 7, 23, 10, 0),
    )


def test_rank_candidates_sorts_by_score_descending() -> None:
    entries = [_entry("LOW", 10.0), _entry("HIGH", 90.0), _entry("MID", 50.0)]

    ranked = rank_candidates(entries)

    assert [entry.symbol for entry in ranked] == ["HIGH", "MID", "LOW"]


def test_rank_candidates_does_not_mutate_input() -> None:
    entries = [_entry("LOW", 10.0), _entry("HIGH", 90.0)]
    original_order = list(entries)

    rank_candidates(entries)

    assert entries == original_order


def test_rank_candidates_handles_empty_list() -> None:
    assert rank_candidates([]) == []


def test_rank_candidates_is_stable_for_ties() -> None:
    a = _entry("A", 50.0)
    b = _entry("B", 50.0)

    ranked = rank_candidates([a, b])

    assert [entry.symbol for entry in ranked] == ["A", "B"]
