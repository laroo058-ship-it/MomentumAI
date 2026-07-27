from app.decision.models import Target
from app.research.feature_attribution import Feature
from app.strategy.attribution import build_strategy_attribution
from app.strategy.gap_and_go import GapAndGoStrategy
from tests.conftest import make_decision_record, make_pattern_match, make_strategy_context


def test_attribution_covers_all_five_extended_features() -> None:
    strategy = GapAndGoStrategy()
    match = make_pattern_match(pattern_name="gap_and_go", confidence=85.0)
    context = make_strategy_context(pattern_matches=[match])
    evaluation = strategy.evaluate(context)

    attribution = build_strategy_attribution(evaluation, context)

    features = {c.feature for c in attribution.contributions}
    assert features == {
        Feature.PATTERN,
        Feature.CONFIDENCE,
        Feature.RESEARCH_PROFILE,
        Feature.MARKET_REGIME,
        Feature.TRADE_PLANNER,
    }


def test_pattern_contribution_matches_suitability() -> None:
    strategy = GapAndGoStrategy()
    match = make_pattern_match(pattern_name="gap_and_go", confidence=85.0)
    context = make_strategy_context(pattern_matches=[match])
    evaluation = strategy.evaluate(context)

    attribution = build_strategy_attribution(evaluation, context)

    pattern = next(c for c in attribution.contributions if c.feature is Feature.PATTERN)
    assert pattern.contribution == evaluation.suitability


def test_research_profile_contribution_is_always_zero() -> None:
    strategy = GapAndGoStrategy()
    match = make_pattern_match(pattern_name="gap_and_go")
    context = make_strategy_context(pattern_matches=[match])
    evaluation = strategy.evaluate(context)

    attribution = build_strategy_attribution(evaluation, context)

    profile = next(c for c in attribution.contributions if c.feature is Feature.RESEARCH_PROFILE)
    assert profile.contribution == 0.0
    assert "default" in profile.explanation


def test_trade_planner_contribution_uses_expected_r_when_available() -> None:
    strategy = GapAndGoStrategy()
    match = make_pattern_match(pattern_name="gap_and_go")
    targets = [Target(label="T1", price=10.6, reward_multiple=2.0)]
    context = make_strategy_context(
        pattern_matches=[match], decision=make_decision_record(targets=targets)
    )
    evaluation = strategy.evaluate(context)

    attribution = build_strategy_attribution(evaluation, context)

    trade_planner = next(c for c in attribution.contributions if c.feature is Feature.TRADE_PLANNER)
    assert trade_planner.contribution == evaluation.trade_plan.expected_r


def test_trade_planner_contribution_zero_when_no_trade_plan() -> None:
    from app.strategy.models import StrategyEvaluation

    context = make_strategy_context(pattern_matches=[])
    evaluation = StrategyEvaluation(
        strategy_name="gap_and_go",
        confidence=0.0,
        suitability=0.0,
        trade_plan=None,
        timestamp=context.timestamp,
    )

    attribution = build_strategy_attribution(evaluation, context)

    trade_planner = next(c for c in attribution.contributions if c.feature is Feature.TRADE_PLANNER)
    assert trade_planner.contribution == 0.0
    assert "No trade plan" in trade_planner.explanation
