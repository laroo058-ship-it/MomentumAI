import yfinance as yf

from app.core.schemas.market_data import IntradayBar, PriceBar
from app.providers.interfaces.market_data import MarketDataProvider


class YahooMarketDataProvider(MarketDataProvider):
    """Fetches historical and intraday price bars from Yahoo Finance via yfinance."""

    def get_price_history(
        self, symbol: str, *, period: str = "6mo", interval: str = "1d"
    ) -> list[PriceBar]:
        """Return historical daily OHLCV bars for `symbol`, oldest first."""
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
        """Return today's intraday OHLCV bars for `symbol`, oldest first."""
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
