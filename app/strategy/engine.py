from app.strategy.context import StrategyContext
from app.strategy.models import StrategyEvaluation
from app.strategy.registry import StrategyRegistry, build_strategy_registry


class StrategyEngine:
    """Evaluates every registered `TradingStrategy` against a `StrategyContext` and
    returns the matching ones, ranked deterministically.

    Ranking key (descending): `suitability`, then `confidence`, then risk-adjusted
    quality (`trade_plan.expected_r`, treated as `-1` when there's no trade plan) --
    every factor is a plain visible field on `StrategyEvaluation`, so ranking never
    hides behind one opaque composite score (this is *why* it ranked where it did,
    answerable by reading three named fields, not a black box). Ties beyond all three
    keys fall back to `strategy_name` alphabetically, so the order is fully
    deterministic and replay-compatible regardless of registration order or how many
    strategies tie exactly.
    """

    def __init__(self, registry: StrategyRegistry | None = None) -> None:
        self._registry = registry if registry is not None else build_strategy_registry()

    def evaluate(self, context: StrategyContext) -> list[StrategyEvaluation]:
        """Every matching `StrategyEvaluation` for `context`, ranked best first."""
        evaluations = self._registry.evaluate(context)
        return sorted(evaluations, key=self._ranking_key)

    @staticmethod
    def _ranking_key(evaluation: StrategyEvaluation) -> tuple[float, float, float, str]:
        expected_r = evaluation.trade_plan.expected_r if evaluation.trade_plan else None
        risk_adjusted = expected_r if expected_r is not None else -1.0
        return (
            -evaluation.suitability,
            -evaluation.confidence,
            -risk_adjusted,
            evaluation.strategy_name,
        )
