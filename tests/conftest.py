from datetime import date, datetime

import pytest

from app.core.schemas.news import NewsItem
from app.providers.float_data import FloatData, FloatDataProvider
from app.providers.market_data import IntradayBar, MarketDataProvider, PriceBar
from app.providers.news import NewsProvider


class FakeMarketDataProvider(MarketDataProvider):
    """Returns canned daily/intraday bar series per symbol, set up by the test."""

    def __init__(self) -> None:
        self.bars_by_symbol: dict[str, list[PriceBar]] = {}
        self.intraday_bars_by_symbol: dict[str, list[IntradayBar]] = {}

    def get_price_history(
        self, symbol: str, *, period: str = "6mo", interval: str = "1d"
    ) -> list[PriceBar]:
        return self.bars_by_symbol.get(symbol, [])

    def get_intraday_bars(
        self, symbol: str, *, interval: str = "1m", include_premarket: bool = True
    ) -> list[IntradayBar]:
        return self.intraday_bars_by_symbol.get(symbol, [])


class FakeFloatDataProvider(FloatDataProvider):
    """Returns canned float data per symbol, set up by the test.

    Raises `NotImplementedError` for unconfigured symbols (like `NullFloatDataProvider`
    would for everything), so stages exercise the same pass-through-unfiltered path.
    """

    def __init__(self) -> None:
        self.float_by_symbol: dict[str, FloatData] = {}

    def get_float(self, symbol: str) -> FloatData:
        if symbol not in self.float_by_symbol:
            raise NotImplementedError(f"No fake float data configured for {symbol}")
        return self.float_by_symbol[symbol]


class FakeNewsProvider(NewsProvider):
    """Returns canned headlines per symbol, set up by the test."""

    def __init__(self) -> None:
        self.headlines_by_symbol: dict[str, list[NewsItem]] = {}

    def get_recent_headlines(self, symbol: str, *, limit: int = 10) -> list[NewsItem]:
        return self.headlines_by_symbol.get(symbol, [])[:limit]


def make_bar(
    day: str, *, open: float, high: float, low: float, close: float, volume: int
) -> PriceBar:
    return PriceBar(
        date=date.fromisoformat(day), open=open, high=high, low=low, close=close, volume=volume
    )


def make_intraday_bar(
    timestamp: str, *, open: float, high: float, low: float, close: float, volume: int
) -> IntradayBar:
    return IntradayBar(
        timestamp=datetime.fromisoformat(timestamp),
        open=open,
        high=high,
        low=low,
        close=close,
        volume=volume,
    )


def make_news_item(symbol: str, *, title: str = "headline") -> NewsItem:
    return NewsItem(
        title=title,
        url=f"https://example.com/{symbol}",
        source="test",
        published_at=datetime(2026, 7, 23, 9, 0),
    )


@pytest.fixture
def fake_market_data() -> FakeMarketDataProvider:
    return FakeMarketDataProvider()


@pytest.fixture
def fake_float_data() -> FakeFloatDataProvider:
    return FakeFloatDataProvider()


@pytest.fixture
def fake_news() -> FakeNewsProvider:
    return FakeNewsProvider()
