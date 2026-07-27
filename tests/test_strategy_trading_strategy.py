from app.core.schemas.regime import RegimeType
from app.strategy.gap_and_go import GapAndGoStrategy
from tests.conftest import (
    make_confidence_result,
    make_decision_record,
    make_pattern_match,
    make_strategy_context,
)


def test_supports_true_when_matching_pattern_present() -> None:
    strategy = GapAndGoStrategy()
    matches = [make_pattern_match(pattern_name="gap_and_go")]

    assert strategy.supports(matches) is True


def test_supports_false_when_no_matching_pattern() -> None:
    strategy = GapAndGoStrategy()
    matches = [make_pattern_match(pattern_name="bull_flag")]

    assert strategy.supports(matches) is False


def test_required_patterns_and_regime() -> None:
    strategy = GapAndGoStrategy()

    assert strategy.required_patterns() == ["gap_and_go"]
    assert strategy.required_market_regime() is RegimeType.BULL
    assert strategy.required_profile() is None


def test_evaluate_reports_pattern_confidence_as_suitability() -> None:
    strategy = GapAndGoStrategy()
    match = make_pattern_match(pattern_name="gap_and_go", confidence=88.0)
    context = make_strategy_context(
        pattern_matches=[match],
        confidence=make_confidence_result(confidence=70.0),
        market_regime=RegimeType.BULL,
    )

    evaluation = strategy.evaluate(context)

    assert evaluation.strategy_name == "gap_and_go"
    assert evaluation.suitability == 88.0
    assert evaluation.confidence == 70.0
    assert any("gap_and_go pattern" in reason for reason in evaluation.reasons)
    assert evaluation.timestamp == context.timestamp


def test_evaluate_penalizes_regime_mismatch() -> None:
    strategy = GapAndGoStrategy(regime_mismatch_penalty=30.0)
    match = make_pattern_match(pattern_name="gap_and_go", confidence=88.0)
    context = make_strategy_context(
        pattern_matches=[match],
        decision=make_decision_record(market_regime=RegimeType.BEAR),
        market_regime=RegimeType.BEAR,
    )

    evaluation = strategy.evaluate(context)

    assert evaluation.suitability == 58.0
    assert any("does not match" in warning for warning in evaluation.warnings)


def test_evaluate_floors_suitability_at_zero() -> None:
    strategy = GapAndGoStrategy(regime_mismatch_penalty=1000.0)
    match = make_pattern_match(pattern_name="gap_and_go", confidence=10.0)
    context = make_strategy_context(
        pattern_matches=[match],
        decision=make_decision_record(market_regime=RegimeType.BEAR),
        market_regime=RegimeType.BEAR,
    )

    evaluation = strategy.evaluate(context)

    assert evaluation.suitability == 0.0


def test_evaluate_with_no_matching_pattern_yields_zero_suitability_and_warning() -> None:
    strategy = GapAndGoStrategy()
    context = make_strategy_context(pattern_matches=[])

    evaluation = strategy.evaluate(context)

    assert evaluation.suitability == 0.0
    assert any("No gap_and_go pattern match" in warning for warning in evaluation.warnings)


def test_trade_plan_none_when_decision_has_no_entry() -> None:
    strategy = GapAndGoStrategy()
    match = make_pattern_match(pattern_name="gap_and_go")
    context = make_strategy_context(
        pattern_matches=[match],
        decision=make_decision_record(entry=None, stop=None),
    )

    evaluation = strategy.evaluate(context)

    assert evaluation.trade_plan is None


def test_trade_plan_delegates_to_trade_planner() -> None:
    strategy = GapAndGoStrategy()
    match = make_pattern_match(pattern_name="gap_and_go", confidence=90.0)
    context = make_strategy_context(pattern_matches=[match])

    plan = strategy.trade_plan(context)

    assert plan is not None
    assert plan.symbol == context.decision.symbol
    assert plan.suggested_entry == context.decision.entry
