import pytest

from app.strategy.bull_flag import BullFlagStrategy
from app.strategy.ema_pullback import EmaPullbackStrategy
from app.strategy.gap_and_go import GapAndGoStrategy
from app.strategy.orb import OrbStrategy
from app.strategy.vwap_bounce import VwapBounceStrategy
from tests.conftest import make_pattern_match, make_strategy_context

STRATEGY_AND_PATTERN = [
    (GapAndGoStrategy, "gap_and_go"),
    (BullFlagStrategy, "bull_flag"),
    (VwapBounceStrategy, "vwap_bounce"),
    (OrbStrategy, "opening_range_breakout"),
    (EmaPullbackStrategy, "ema_pullback"),
]


@pytest.mark.parametrize(("strategy_cls", "pattern_name"), STRATEGY_AND_PATTERN)
def test_supports_only_its_own_pattern(strategy_cls, pattern_name: str) -> None:
    strategy = strategy_cls()

    assert strategy.supports([make_pattern_match(pattern_name=pattern_name)]) is True
    assert strategy.supports([make_pattern_match(pattern_name="not_a_real_pattern")]) is False


@pytest.mark.parametrize(("strategy_cls", "pattern_name"), STRATEGY_AND_PATTERN)
def test_evaluate_produces_a_trade_plan_when_decision_has_entry(strategy_cls, pattern_name) -> None:
    strategy = strategy_cls()
    context = make_strategy_context(
        pattern_matches=[make_pattern_match(pattern_name=pattern_name, confidence=85.0)]
    )

    evaluation = strategy.evaluate(context)

    assert evaluation.strategy_name == strategy.name()
    assert evaluation.trade_plan is not None
    assert evaluation.suitability == 85.0


def test_from_settings_wires_regime_mismatch_penalty() -> None:
    from app.config.settings import StrategySettings

    settings = StrategySettings(regime_mismatch_penalty=42.0)
    strategy = GapAndGoStrategy.from_settings(settings)

    assert strategy._regime_mismatch_penalty == 42.0
