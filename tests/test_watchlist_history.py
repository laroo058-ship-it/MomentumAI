from datetime import datetime

from app.core.schemas.market_data import StockQuote
from app.core.schemas.watchlist import WatchlistEntry, WatchlistIndicators
from app.watchlist.history import WatchlistHistory


def _entry(symbol: str, score: float, timestamp: datetime) -> WatchlistEntry:
    return WatchlistEntry(
        symbol=symbol,
        quote=StockQuote(symbol=symbol, price=10.0, volume=1000, timestamp=timestamp),
        indicators=WatchlistIndicators(),
        score=score,
        timestamp=timestamp,
    )


def test_for_symbol_returns_empty_list_when_nothing_recorded() -> None:
    history = WatchlistHistory()
    assert history.for_symbol("AAPL") == []


def test_record_appends_in_order() -> None:
    history = WatchlistHistory()
    first = _entry("AAPL", 10.0, datetime(2026, 7, 23, 10, 0))
    second = _entry("AAPL", 20.0, datetime(2026, 7, 23, 10, 1))

    history.record(first)
    history.record(second)

    assert history.for_symbol("AAPL") == [first, second]


def test_record_normalizes_symbol_case() -> None:
    history = WatchlistHistory()
    entry = _entry("aapl", 10.0, datetime(2026, 7, 23, 10, 0))

    history.record(entry)

    assert history.for_symbol("AAPL") == [entry]
    assert history.for_symbol("aapl") == [entry]


def test_record_all_records_multiple_symbols() -> None:
    history = WatchlistHistory()
    aapl = _entry("AAPL", 10.0, datetime(2026, 7, 23, 10, 0))
    tsla = _entry("TSLA", 20.0, datetime(2026, 7, 23, 10, 0))

    history.record_all([aapl, tsla])

    assert history.for_symbol("AAPL") == [aapl]
    assert history.for_symbol("TSLA") == [tsla]


def test_latest_returns_the_most_recent_entry() -> None:
    history = WatchlistHistory()
    history.record(_entry("AAPL", 10.0, datetime(2026, 7, 23, 10, 0)))
    second = _entry("AAPL", 20.0, datetime(2026, 7, 23, 10, 1))
    history.record(second)

    assert history.latest("AAPL") == second


def test_latest_returns_none_when_nothing_recorded() -> None:
    history = WatchlistHistory()
    assert history.latest("AAPL") is None


def test_clear_removes_everything() -> None:
    history = WatchlistHistory()
    history.record(_entry("AAPL", 10.0, datetime(2026, 7, 23, 10, 0)))

    history.clear()

    assert history.for_symbol("AAPL") == []
    assert history.latest("AAPL") is None


def test_histories_for_different_symbols_are_independent() -> None:
    history = WatchlistHistory()
    aapl = _entry("AAPL", 10.0, datetime(2026, 7, 23, 10, 0))
    history.record(aapl)

    assert history.for_symbol("TSLA") == []
    assert history.for_symbol("AAPL") == [aapl]
