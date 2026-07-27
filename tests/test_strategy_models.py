from datetime import datetime

from app.strategy.models import StrategyEvaluation


def test_constructs_with_no_trade_plan() -> None:
    evaluation = StrategyEvaluation(
        strategy_name="gap_and_go",
        confidence=80.0,
        suitability=75.0,
        reasons=["Matches gap_and_go pattern"],
        warnings=[],
        trade_plan=None,
        timestamp=datetime(2026, 7, 23, 10, 0),
    )

    assert evaluation.strategy_name == "gap_and_go"
    assert evaluation.trade_plan is None


def test_reasons_and_warnings_default_empty() -> None:
    evaluation = StrategyEvaluation(
        strategy_name="gap_and_go",
        confidence=80.0,
        suitability=75.0,
        trade_plan=None,
        timestamp=datetime(2026, 7, 23, 10, 0),
    )

    assert evaluation.reasons == []
    assert evaluation.warnings == []
