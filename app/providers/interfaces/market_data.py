from abc import ABC, abstractmethod

from app.core.schemas.market_data import IntradayBar, PriceBar


class MarketDataProvider(ABC):
    """Supplies historical and intraday price bars for a symbol."""

    @abstractmethod
    def get_price_history(
        self, symbol: str, *, period: str = "6mo", interval: str = "1d"
    ) -> list[PriceBar]:
        """Return historical daily OHLCV bars for `symbol`, oldest first."""

    @abstractmethod
    def get_intraday_bars(
        self, symbol: str, *, interval: str = "1m", include_premarket: bool = True
    ) -> list[IntradayBar]:
        """Return today's intraday OHLCV bars for `symbol`, oldest first."""


def closing_prices(bars: list[PriceBar]) -> list[float]:
    """Extract closing prices, oldest first, e.g. for feeding into the regime engine."""
    return [bar.close for bar in bars]
