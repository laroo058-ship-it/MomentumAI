import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest

from app.core.schemas.market_data import StockQuote
from app.watchlist.quote_cache import QuoteCache
from tests.conftest import make_bar, make_intraday_bar


class _FakeClock:
    def __init__(self, start: datetime) -> None:
        self.now = start

    def __call__(self) -> datetime:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)


def test_get_quote_derives_from_latest_intraday_bar(fake_market_data) -> None:
    fake_market_data.intraday_bars_by_symbol["AAPL"] = [
        make_intraday_bar(
            "2026-07-23T09:30:00", open=10, high=10.5, low=9.9, close=10.2, volume=500
        ),
        make_intraday_bar(
            "2026-07-23T09:31:00", open=10.2, high=10.6, low=10.1, close=10.4, volume=600
        ),
    ]
    cache = QuoteCache(fake_market_data)

    quote = cache.get_quote("AAPL")

    assert quote.symbol == "AAPL"
    assert quote.price == 10.4
    assert quote.volume == 600


def test_get_quote_falls_back_to_latest_daily_bar_without_intraday_data(fake_market_data) -> None:
    fake_market_data.bars_by_symbol["AAPL"] = [
        make_bar("2026-07-22", open=10, high=11, low=9, close=10.5, volume=1000),
        make_bar("2026-07-23", open=10.5, high=11.5, low=10.4, close=11.0, volume=1200),
    ]
    cache = QuoteCache(fake_market_data)

    quote = cache.get_quote("AAPL")

    assert quote.price == 11.0
    assert quote.volume == 1200


def test_get_quote_raises_when_no_data_at_all(fake_market_data) -> None:
    cache = QuoteCache(fake_market_data)

    with pytest.raises(ValueError, match="No price data available"):
        cache.get_quote("UNKNOWN")


def test_get_quote_is_cached_within_ttl(fake_market_data) -> None:
    fake_market_data.intraday_bars_by_symbol["AAPL"] = [
        make_intraday_bar("2026-07-23T09:30:00", open=10, high=10, low=10, close=10.0, volume=500),
    ]
    clock = _FakeClock(datetime(2026, 7, 23, 9, 30, tzinfo=UTC))
    cache = QuoteCache(fake_market_data, ttl_seconds=5.0, clock=clock)

    first = cache.get_quote("AAPL")

    fake_market_data.intraday_bars_by_symbol["AAPL"] = [
        make_intraday_bar("2026-07-23T09:31:00", open=99, high=99, low=99, close=99.0, volume=999),
    ]
    clock.advance(2.0)
    second = cache.get_quote("AAPL")

    assert first.price == second.price == 10.0


def test_get_quote_refetches_after_ttl_expires(fake_market_data) -> None:
    fake_market_data.intraday_bars_by_symbol["AAPL"] = [
        make_intraday_bar("2026-07-23T09:30:00", open=10, high=10, low=10, close=10.0, volume=500),
    ]
    clock = _FakeClock(datetime(2026, 7, 23, 9, 30, tzinfo=UTC))
    cache = QuoteCache(fake_market_data, ttl_seconds=5.0, clock=clock)

    cache.get_quote("AAPL")

    fake_market_data.intraday_bars_by_symbol["AAPL"] = [
        make_intraday_bar("2026-07-23T09:31:00", open=99, high=99, low=99, close=99.0, volume=999),
    ]
    clock.advance(10.0)
    refreshed = cache.get_quote("AAPL")

    assert refreshed.price == 99.0


def test_invalidate_forces_refetch(fake_market_data) -> None:
    fake_market_data.intraday_bars_by_symbol["AAPL"] = [
        make_intraday_bar("2026-07-23T09:30:00", open=10, high=10, low=10, close=10.0, volume=500),
    ]
    cache = QuoteCache(fake_market_data, ttl_seconds=999.0)

    cache.get_quote("AAPL")

    fake_market_data.intraday_bars_by_symbol["AAPL"] = [
        make_intraday_bar("2026-07-23T09:31:00", open=99, high=99, low=99, close=99.0, volume=999),
    ]
    cache.invalidate("AAPL")
    refreshed = cache.get_quote("AAPL")

    assert refreshed.price == 99.0


def test_clear_forces_refetch_for_all_symbols(fake_market_data) -> None:
    fake_market_data.intraday_bars_by_symbol["AAPL"] = [
        make_intraday_bar("2026-07-23T09:30:00", open=10, high=10, low=10, close=10.0, volume=500),
    ]
    cache = QuoteCache(fake_market_data, ttl_seconds=999.0)
    cache.get_quote("AAPL")

    fake_market_data.intraday_bars_by_symbol["AAPL"] = [
        make_intraday_bar("2026-07-23T09:31:00", open=99, high=99, low=99, close=99.0, volume=999),
    ]
    cache.clear()
    refreshed = cache.get_quote("AAPL")

    assert refreshed.price == 99.0


def test_get_returns_none_when_nothing_cached(fake_market_data) -> None:
    cache = QuoteCache(fake_market_data)
    assert cache.get("AAPL") is None


def test_update_seeds_the_cache_without_a_provider_call(fake_market_data) -> None:
    cache = QuoteCache(fake_market_data)
    quote = StockQuote(
        symbol="AAPL", price=42.0, volume=100, timestamp=datetime(2026, 7, 23, 10, 0)
    )

    cache.update("AAPL", quote)

    assert cache.get("AAPL") == quote


def test_get_does_not_fetch_or_check_ttl(fake_market_data) -> None:
    quote = StockQuote(
        symbol="AAPL", price=42.0, volume=100, timestamp=datetime(2026, 7, 23, 10, 0)
    )
    clock = _FakeClock(datetime(2026, 7, 23, 9, 30, tzinfo=UTC))
    cache = QuoteCache(fake_market_data, ttl_seconds=1.0, clock=clock)
    cache.update("AAPL", quote)

    clock.advance(1000.0)  # far past the TTL

    # get() is a plain lookup -- still returns the seeded quote, no provider call,
    # even though fake_market_data has no data configured for AAPL at all
    assert cache.get("AAPL") == quote


def test_all_quotes_returns_a_snapshot_of_the_cache(fake_market_data) -> None:
    cache = QuoteCache(fake_market_data)
    aapl = StockQuote(symbol="AAPL", price=1.0, volume=1, timestamp=datetime(2026, 7, 23, 10, 0))
    tsla = StockQuote(symbol="TSLA", price=2.0, volume=2, timestamp=datetime(2026, 7, 23, 10, 0))
    cache.update("AAPL", aapl)
    cache.update("TSLA", tsla)

    assert cache.all_quotes() == {"AAPL": aapl, "TSLA": tsla}


def test_all_quotes_snapshot_is_independent_of_later_mutation(fake_market_data) -> None:
    cache = QuoteCache(fake_market_data)
    cache.update(
        "AAPL",
        StockQuote(symbol="AAPL", price=1.0, volume=1, timestamp=datetime(2026, 7, 23, 10, 0)),
    )

    snapshot = cache.all_quotes()
    cache.update(
        "AAPL",
        StockQuote(symbol="AAPL", price=2.0, volume=1, timestamp=datetime(2026, 7, 23, 10, 1)),
    )

    assert snapshot["AAPL"].price == 1.0


def test_concurrent_updates_from_many_threads_do_not_corrupt_the_cache(fake_market_data) -> None:
    cache = QuoteCache(fake_market_data)
    symbols = [f"SYM{i}" for i in range(50)]

    def _write(symbol: str) -> None:
        for i in range(20):
            cache.update(
                symbol,
                StockQuote(
                    symbol=symbol, price=float(i), volume=i, timestamp=datetime(2026, 7, 23, 10, 0)
                ),
            )

    with ThreadPoolExecutor(max_workers=10) as executor:
        list(executor.map(_write, symbols))

    all_quotes = cache.all_quotes()
    assert set(all_quotes) == set(symbols)
    for symbol in symbols:
        assert all_quotes[symbol].price == 19.0  # last write for each symbol won


def test_concurrent_reads_and_writes_do_not_raise(fake_market_data) -> None:
    cache = QuoteCache(fake_market_data)
    cache.update(
        "AAPL",
        StockQuote(symbol="AAPL", price=1.0, volume=1, timestamp=datetime(2026, 7, 23, 10, 0)),
    )
    stop = threading.Event()
    errors: list[Exception] = []

    def _reader() -> None:
        while not stop.is_set():
            try:
                cache.get("AAPL")
                cache.all_quotes()
            except Exception as exc:  # pragma: no cover - failure path
                errors.append(exc)

    def _writer() -> None:
        for i in range(200):
            cache.update(
                "AAPL",
                StockQuote(
                    symbol="AAPL", price=float(i), volume=i, timestamp=datetime(2026, 7, 23, 10, 0)
                ),
            )

    readers = [threading.Thread(target=_reader) for _ in range(4)]
    for reader in readers:
        reader.start()

    writer = threading.Thread(target=_writer)
    writer.start()
    writer.join()
    stop.set()
    for reader in readers:
        reader.join()

    assert errors == []
