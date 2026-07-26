from app.strategy.bull_flag import BullFlagStrategy
from app.strategy.engine import StrategyEngine
from app.strategy.gap_and_go import GapAndGoStrategy
from app.strategy.registry import StrategyRegistry
from tests.conftest import make_pattern_match, make_strategy_context


def _engine_with(*strategies) -> StrategyEngine:
    registry = StrategyRegistry()
    for strategy in strategies:
        registry.register(strategy)
    return StrategyEngine(registry)


def test_ranks_by_suitability_descending() -> None:
    engine = _engine_with(GapAndGoStrategy(), BullFlagStrategy())
    context = make_strategy_context(
        pattern_matches=[
            make_pattern_match(pattern_name="gap_and_go", confidence=60.0),
            make_pattern_match(pattern_name="bull_flag", confidence=95.0),
        ]
    )

    ranked = engine.evaluate(context)

    assert [e.strategy_name for e in ranked] == ["bull_flag", "gap_and_go"]


def test_ranking_is_deterministic_across_runs() -> None:
    engine = _engine_with(GapAndGoStrategy(), BullFlagStrategy())
    context = make_strategy_context(
        pattern_matches=[
            make_pattern_match(pattern_name="gap_and_go", confidence=80.0),
            make_pattern_match(pattern_name="bull_flag", confidence=80.0),
        ]
    )

    first_run = [e.strategy_name for e in engine.evaluate(context)]
    second_run = [e.strategy_name for e in engine.evaluate(context)]

    # Equal suitability/confidence/expected_r -> tie-break alphabetically by name.
    assert first_run == second_run == ["bull_flag", "gap_and_go"]


def test_no_matching_strategies_returns_empty_list() -> None:
    engine = _engine_with(GapAndGoStrategy())
    context = make_strategy_context(pattern_matches=[])

    assert engine.evaluate(context) == []


def test_default_registry_wires_all_five_strategies() -> None:
    engine = StrategyEngine()
    context = make_strategy_context(
        pattern_matches=[make_pattern_match(pattern_name="ema_pullback", confidence=90.0)]
    )

    ranked = engine.evaluate(context)

    assert [e.strategy_name for e in ranked] == ["ema_pullback"]
