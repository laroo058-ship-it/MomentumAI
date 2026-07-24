from app.config.settings import ScannerSettings
from app.core.pipeline import Pipeline
from app.core.schemas.trade import TradeSide
from app.pipeline import build_momentum_pipeline
from tests.conftest import make_bar


def test_full_pipeline_produces_a_trade_for_a_qualifying_symbol(fake_market_data) -> None:
    fake_market_data.bars_by_symbol["WINNER"] = [
        make_bar("2026-07-21", open=10, high=10, low=10, close=10.0, volume=1000),
        make_bar("2026-07-22", open=10.8, high=11, low=10.5, close=10.9, volume=3000),
    ]

    settings = ScannerSettings(
        price_min=1.0,
        price_max=20.0,
        gap_min_pct=2.0,
        rvol_min=0.0,
        trade_account_equity=10_000.0,
        trade_risk_pct_per_trade=0.01,
    )
    pipeline = build_momentum_pipeline(market_data=fake_market_data, settings=settings)

    trades = pipeline.run(["WINNER"])

    assert isinstance(pipeline, Pipeline)
    assert len(trades) == 1
    trade = trades[0]
    assert trade.symbol == "WINNER"
    assert trade.side is TradeSide.BUY
    assert trade.price == 10.9
    assert trade.stop_price is not None
    assert trade.target_price is not None


def test_full_pipeline_produces_no_trades_when_nothing_survives(fake_market_data) -> None:
    pipeline = build_momentum_pipeline(market_data=fake_market_data)

    assert pipeline.run(["UNKNOWN"]) == []
