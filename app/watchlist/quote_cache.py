import threading
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from app.core.logger import logger
from app.core.schemas.market_data import StockQuote
from app.providers.interfaces.market_data import MarketDataProvider


class QuoteCache:
    """Thread-safe cache of the latest `StockQuote` per symbol, with a TTL for
    provider-fetched quotes.

    `get_quote()` is the main workflow: return a cached quote if still fresh,
    otherwise fetch a new one from the provider and cache it. `update()`/`get()`/
    `all_quotes()` are a lower-level, provider-agnostic interface for directly
    reading or seeding the cache (e.g. from an external live feed, or in tests)
    without triggering a fetch. Derives fetched quotes from the latest intraday
    bar (falling back to the latest daily bar) rather than requiring a separate
    `MarketDataProvider` method -- keeps the provider interface unchanged.

    All access goes through a single lock, so concurrent reads/writes from
    multiple threads (e.g. a background refresh loop alongside request handlers)
    can't corrupt the cache.
    """

    def __init__(
        self,
        market_data: MarketDataProvider,
        *,
        ttl_seconds: float = 5.0,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._market_data = market_data
        self._ttl = timedelta(seconds=ttl_seconds)
        self._clock = clock or (lambda: datetime.now(UTC))
        self._cache: dict[str, tuple[StockQuote, datetime]] = {}
        self._lock = threading.Lock()

    def get_quote(self, symbol: str) -> StockQuote:
        """Return a fresh quote for `symbol`: cached if within the TTL, else fetched."""
        now = self._clock()
        with self._lock:
            cached = self._cache.get(symbol)
            if cached is not None:
                quote, cached_at = cached
                if now - cached_at < self._ttl:
                    return quote

        quote = self._fetch_quote(symbol)
        with self._lock:
            self._cache[symbol] = (quote, now)
        logger.debug("Fetched quote for {}: {}", symbol, quote.price)
        return quote

    def update(self, symbol: str, quote: StockQuote) -> None:
        """Directly store `quote` for `symbol`, bypassing the provider entirely."""
        with self._lock:
            self._cache[symbol] = (quote, self._clock())

    def get(self, symbol: str) -> StockQuote | None:
        """Return the cached quote for `symbol`, or `None` if nothing is cached.

        Unlike `get_quote()`, this never fetches and never checks the TTL --
        a plain, read-only lookup of whatever is currently in the cache.
        """
        with self._lock:
            cached = self._cache.get(symbol)
        return cached[0] if cached is not None else None

    def all_quotes(self) -> dict[str, StockQuote]:
        """Return a snapshot of every currently cached quote, keyed by symbol."""
        with self._lock:
            return {symbol: entry[0] for symbol, entry in self._cache.items()}

    def invalidate(self, symbol: str) -> None:
        """Evict `symbol`'s cached quote, if any, forcing the next `get_quote()` to fetch."""
        with self._lock:
            self._cache.pop(symbol, None)

    def clear(self) -> None:
        """Evict every cached quote."""
        with self._lock:
            self._cache.clear()

    def _fetch_quote(self, symbol: str) -> StockQuote:
        intraday_bars = self._market_data.get_intraday_bars(symbol)
        if intraday_bars:
            latest = intraday_bars[-1]
            return StockQuote(
                symbol=symbol, price=latest.close, volume=latest.volume, timestamp=latest.timestamp
            )

        daily_bars = self._market_data.get_price_history(symbol, period="5d", interval="1d")
        if not daily_bars:
            raise ValueError(f"No price data available for {symbol}")
        latest_daily = daily_bars[-1]
        return StockQuote(
            symbol=symbol,
            price=latest_daily.close,
            volume=latest_daily.volume,
            timestamp=datetime.combine(latest_daily.date, datetime.min.time(), tzinfo=UTC),
        )
