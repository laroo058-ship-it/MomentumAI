from datetime import datetime

from app.indicators.engine import IndicatorEngine
from tests.conftest import make_bar, make_intraday_bar


def _seed(fake_market_data, symbol: str) -> None:
    bars = [
        make_bar(
            f"2026-06-{i:02d}",
            open=10 + i * 0.1,
            high=10 + i * 0.1 + 0.5,
            low=10 + i * 0.1 - 0.5,
            close=10 + i * 0.5,
            volume=1000 + i * 10,
        )
        for i in range(1, 25)
    ]
    fake_market_data.bars_by_symbol[symbol] = bars
    fake_market_data.intraday_bars_by_symbol[symbol] = [
        make_intraday_bar(
            "2026-07-23T09:30:00",
            open=bars[-1].close,
            high=bars[-1].close + 1,
            low=bars[-1].close - 0.5,
            close=bars[-1].close + 0.5,
            volume=500,
        ),
    ]


def test_snapshot_composes_every_indicator(fake_market_data) -> None:
    _seed(fake_market_data, "AAPL")
    engine = IndicatorEngine(fake_market_data)

    snapshot = engine.snapshot("AAPL", now=datetime(2026, 7, 23, 10, 0))

    assert snapshot.symbol == "AAPL"
    assert snapshot.ema9 is not None
    assert snapshot.ema20 is not None
    assert snapshot.atr is not None
    assert snapshot.vwap is not None
    assert snapshot.rvol is not None
    assert snapshot.opening_range is not None
    assert snapshot.support_resistance is not None
    assert snapshot.timestamp == datetime(2026, 7, 23, 10, 0)


def test_snapshot_fields_are_none_with_insufficient_data(fake_market_data) -> None:
    fake_market_data.bars_by_symbol["THIN"] = [
        make_bar("2026-07-23", open=10, high=10, low=10, close=10, volume=1000)
    ]
    engine = IndicatorEngine(fake_market_data)

    snapshot = engine.snapshot("THIN", now=datetime(2026, 7, 23, 10, 0))

    assert snapshot.ema9 is None
    assert snapshot.ema20 is None
    assert snapshot.atr is None
    assert snapshot.vwap is None
    assert snapshot.rvol is None
    assert snapshot.opening_range is None
    # support/resistance only needs >=1 bar
    assert snapshot.support_resistance is not None


def test_snapshot_defaults_timestamp_to_now(fake_market_data) -> None:
    _seed(fake_market_data, "AAPL")
    engine = IndicatorEngine(fake_market_data)

    snapshot = engine.snapshot("AAPL")

    assert snapshot.timestamp is not None


def test_respects_configured_periods(fake_market_data) -> None:
    _seed(fake_market_data, "AAPL")
    engine = IndicatorEngine(
        fake_market_data, ema_short=3, ema_long=5, atr_period=3, support_resistance_lookback=3
    )

    snapshot = engine.snapshot("AAPL", now=datetime(2026, 7, 23, 10, 0))

    assert snapshot.ema9 is not None
    assert snapshot.ema20 is not None
    assert snapshot.support_resistance is not None
