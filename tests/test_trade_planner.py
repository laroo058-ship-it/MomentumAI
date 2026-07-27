from app.core.schemas.scanner import PatternType, ScanCandidate
from app.core.schemas.trade import TradeSide
from app.planner.trade_planner import TradePlannerStage


def test_plans_a_trade_for_a_priced_candidate() -> None:
    planner = TradePlannerStage(
        stop_pct=0.10, reward_multiple=2.0, account_equity=10_000.0, risk_pct_per_trade=0.01
    )
    candidate = ScanCandidate(
        symbol="AAPL", price=100.0, score=0.8, patterns=[PatternType.NEW_HIGH]
    )

    trades = planner.apply([candidate])

    assert len(trades) == 1
    trade = trades[0]
    assert trade.symbol == "AAPL"
    assert trade.side is TradeSide.BUY
    assert trade.price == 100.0
    assert trade.stop_price == 90.0
    assert trade.target_price == 120.0
    assert trade.quantity == 10
    assert "new_high" in trade.reason


def test_skips_candidates_with_no_price() -> None:
    planner = TradePlannerStage()
    candidate = ScanCandidate(symbol="AAPL", score=0.9)

    assert planner.apply([candidate]) == []


def test_skips_candidates_below_min_score() -> None:
    planner = TradePlannerStage(min_score=0.5)
    candidate = ScanCandidate(symbol="AAPL", price=100.0, score=0.2)

    assert planner.apply([candidate]) == []


def test_default_reason_when_no_criteria_or_patterns() -> None:
    planner = TradePlannerStage(account_equity=10_000.0, risk_pct_per_trade=0.01)
    candidate = ScanCandidate(symbol="AAPL", price=100.0, score=0.5)

    trade = planner.apply([candidate])[0]

    assert trade.reason == "momentum scan"


def test_skips_when_position_size_rounds_to_zero() -> None:
    planner = TradePlannerStage(stop_pct=0.03, account_equity=1.0, risk_pct_per_trade=0.01)
    candidate = ScanCandidate(symbol="AAPL", price=100.0, score=0.5)

    assert planner.apply([candidate]) == []
