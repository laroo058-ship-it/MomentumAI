from abc import ABC, abstractmethod

import yfinance as yf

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


class YFinanceMarketDataProvider(MarketDataProvider):
    """Fetches historical and intraday price bars from Yahoo Finance via yfinance."""

    def get_price_history(
        self, symbol: str, *, period: str = "6mo", interval: str = "1d"
    ) -> list[PriceBar]:
        history = yf.Ticker(symbol).history(period=period, interval=interval)
        return [
            PriceBar(
                date=row.Index.date(),
                open=float(row.Open),
                high=float(row.High),
                low=float(row.Low),
                close=float(row.Close),
                volume=int(row.Volume),
            )
            for row in history.itertuples()
        ]

    def get_intraday_bars(
        self, symbol: str, *, interval: str = "1m", include_premarket: bool = True
    ) -> list[IntradayBar]:
        history = yf.Ticker(symbol).history(
            period="1d", interval=interval, prepost=include_premarket
        )
        return [
            IntradayBar(
                timestamp=row.Index.to_pydatetime(),
                open=float(row.Open),
                high=float(row.High),
                low=float(row.Low),
                close=float(row.Close),
                volume=int(row.Volume),
            )
            for row in history.itertuples()
        ]


def closing_prices(bars: list[PriceBar]) -> list[float]:
    """Extract closing prices, oldest first, e.g. for feeding into the regime engine."""
    return [bar.close for bar in bars]
