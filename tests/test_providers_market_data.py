import pandas as pd

import app.providers.implementations.yahoo as yahoo_module
from app.core.schemas.market_data import PriceBar
from app.providers.implementations.yahoo import YahooMarketDataProvider
from app.providers.interfaces.market_data import closing_prices


class _FakeTicker:
    def __init__(self, symbol: str) -> None:
        self.symbol = symbol

    def history(self, *, period: str, interval: str) -> pd.DataFrame:
        index = pd.to_datetime(["2026-07-20", "2026-07-21", "2026-07-22"])
        return pd.DataFrame(
            {
                "Open": [100.0, 101.0, 102.0],
                "High": [101.0, 102.0, 103.0],
                "Low": [99.0, 100.0, 101.0],
                "Close": [100.5, 101.5, 102.5],
                "Volume": [1000, 1100, 1200],
            },
            index=index,
        )


def test_get_price_history_maps_yfinance_rows(monkeypatch) -> None:
    monkeypatch.setattr(yahoo_module.yf, "Ticker", _FakeTicker)

    provider = YahooMarketDataProvider()
    bars = provider.get_price_history("AAPL", period="5d", interval="1d")

    assert len(bars) == 3
    assert all(isinstance(bar, PriceBar) for bar in bars)
    assert bars[0].close == 100.5
    assert bars[-1].volume == 1200


def test_closing_prices_helper() -> None:
    bars = [
        PriceBar(date="2026-07-20", open=1, high=1, low=1, close=10.0, volume=1),
        PriceBar(date="2026-07-21", open=1, high=1, low=1, close=11.0, volume=1),
    ]
    assert closing_prices(bars) == [10.0, 11.0]
