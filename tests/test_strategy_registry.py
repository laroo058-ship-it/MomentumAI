from app.config.settings import StrategySettings
from app.strategy.gap_and_go import GapAndGoStrategy
from app.strategy.registry import StrategyRegistry, build_strategy_registry
from tests.conftest import make_pattern_match, make_strategy_context


def test_register_and_get() -> None:
    registry = StrategyRegistry()
    strategy = GapAndGoStrategy()

    registry.register(strategy)

    assert registry.get("gap_and_go") is strategy


def test_get_missing_returns_none() -> None:
    registry = StrategyRegistry()

    assert registry.get("nope") is None


def test_register_replaces_same_name() -> None:
    registry = StrategyRegistry()
    first = GapAndGoStrategy(regime_mismatch_penalty=10.0)
    second = GapAndGoStrategy(regime_mismatch_penalty=20.0)

    registry.register(first)
    registry.register(second)

    assert registry.get("gap_and_go") is second
    assert registry.list() == [second]


def test_unregister_removes() -> None:
    registry = StrategyRegistry()
    registry.register(GapAndGoStrategy())

    registry.unregister("gap_and_go")

    assert registry.get("gap_and_go") is None
    assert registry.list() == []


def test_unregister_missing_is_a_no_op() -> None:
    registry = StrategyRegistry()

    registry.unregister("nope")  # must not raise


def test_list_returns_registration_order() -> None:
    registry = StrategyRegistry()
    a, b = GapAndGoStrategy(), GapAndGoStrategy()
    a.STRATEGY_NAME = "a"
    b.STRATEGY_NAME = "b"

    registry.register(a)
    registry.register(b)

    assert [s.name() for s in registry.list()] == ["a", "b"]


def test_evaluate_excludes_non_matching_strategies() -> None:
    registry = build_strategy_registry(StrategySettings())
    context = make_strategy_context(pattern_matches=[make_pattern_match(pattern_name="gap_and_go")])

    evaluations = registry.evaluate(context)

    assert [e.strategy_name for e in evaluations] == ["gap_and_go"]


def test_evaluate_with_no_matches_returns_empty_list() -> None:
    registry = build_strategy_registry(StrategySettings())
    context = make_strategy_context(pattern_matches=[])

    assert registry.evaluate(context) == []


def test_build_strategy_registry_registers_all_five() -> None:
    registry = build_strategy_registry(StrategySettings())

    names = {s.name() for s in registry.list()}

    assert names == {"gap_and_go", "bull_flag", "vwap_bounce", "orb", "ema_pullback"}
