from datetime import datetime

import pytest
from pydantic import ValidationError

from app.core.schemas.market_data import MarketSnapshot, StockQuote
from app.core.schemas.scanner import ScanResult
from app.core.schemas.session import MarketSession
from app.core.schemas.stock import Stock
from app.core.schemas.strategy import StrategyMatch
from app.core.schemas.trade import Trade, TradeSide


def test_trade_roundtrip() -> None:
    trade = Trade(
        symbol="AAPL",
        side=TradeSide.BUY,
        quantity=10,
        price=150.25,
        timestamp=datetime(2026, 7, 23, 9, 30),
        reason="breakout above resistance",
    )
    assert trade.side is TradeSide.BUY
    assert trade.reason == "breakout above resistance"


def test_trade_is_immutable() -> None:
    trade = Trade(
        symbol="AAPL",
        side=TradeSide.SELL,
        quantity=5,
        price=100.0,
        timestamp=datetime(2026, 7, 23, 9, 30),
    )
    with pytest.raises(ValidationError):
        trade.quantity = 100  # type: ignore[misc]


def test_stock_defaults_sector_to_none() -> None:
    stock = Stock(symbol="AAPL", name="Apple Inc.", exchange="NASDAQ")
    assert stock.sector is None


def test_scan_result_holds_matched_criteria() -> None:
    result = ScanResult(
        symbol="AAPL",
        price=5.11,
        gap_pct=38.0,
        rvol=17.0,
        shares_float=7_200_000,
        market_cap=None,
        catalyst="FDA",
        vwap=5.0,
        above_vwap=True,
        ema9=None,
        ema20=None,
        atr=None,
        matched_criteria=["volume_spike", "gap_up"],
        patterns=[],
        score=0.87,
        scanned_at=datetime(2026, 7, 23, 9, 30),
    )
    assert result.matched_criteria == ["volume_spike", "gap_up"]


def test_stock_quote_is_immutable() -> None:
    quote = StockQuote(
        symbol="AAPL", price=150.25, volume=1_000_000, timestamp=datetime(2026, 7, 23, 9, 30)
    )
    with pytest.raises(ValidationError):
        quote.price = 200.0  # type: ignore[misc]


def test_market_snapshot_defaults_quotes_to_empty() -> None:
    snapshot = MarketSnapshot(
        timestamp=datetime(2026, 7, 23, 9, 30), session=MarketSession.OPENING_DRIVE
    )
    assert snapshot.quotes == []


def test_market_snapshot_holds_quotes() -> None:
    quote = StockQuote(
        symbol="AAPL", price=150.25, volume=1_000_000, timestamp=datetime(2026, 7, 23, 9, 30)
    )
    snapshot = MarketSnapshot(
        timestamp=datetime(2026, 7, 23, 9, 30),
        session=MarketSession.MOMENTUM_WINDOW,
        quotes=[quote],
    )
    assert snapshot.quotes[0].symbol == "AAPL"
    assert snapshot.session is MarketSession.MOMENTUM_WINDOW


def test_stock_quote_defaults_previous_close_to_none() -> None:
    quote = StockQuote(
        symbol="AAPL", price=150.25, volume=1_000_000, timestamp=datetime(2026, 7, 23, 9, 30)
    )
    assert quote.previous_close is None


def test_strategy_match_defaults_win_rate_to_none() -> None:
    match = StrategyMatch(
        symbol="AAPL",
        strategy_name="MomentumWindowStrategy",
        matched=True,
        timestamp=datetime(2026, 7, 23, 9, 30),
    )
    assert match.win_rate is None


def test_strategy_match_is_immutable() -> None:
    match = StrategyMatch(
        symbol="AAPL",
        strategy_name="MomentumWindowStrategy",
        matched=False,
        timestamp=datetime(2026, 7, 23, 9, 30),
    )
    with pytest.raises(ValidationError):
        match.matched = True  # type: ignore[misc]
