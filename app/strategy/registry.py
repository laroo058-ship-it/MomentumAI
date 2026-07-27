from app.config.settings import StrategySettings, get_settings
from app.strategy.bull_flag import BullFlagStrategy
from app.strategy.context import StrategyContext
from app.strategy.ema_pullback import EmaPullbackStrategy
from app.strategy.gap_and_go import GapAndGoStrategy
from app.strategy.models import StrategyEvaluation
from app.strategy.orb import OrbStrategy
from app.strategy.trading_strategy import TradingStrategy
from app.strategy.vwap_bounce import VwapBounceStrategy


class StrategyRegistry:
    """Holds the set of registered `TradingStrategy`s and runs them against a context.

    Mirrors `app.patterns.PatternRegistry`'s exact convention (`register`/
    `unregister`/`get`/`evaluate`) with one deliberate naming difference: `list()`
    instead of `all()`, matching how the Sprint 6 spec that introduced this registry
    names the method. Registration is by `strategy.name()` -- registering a second
    strategy under an already-used name replaces the first (last registration wins),
    same as `PatternRegistry`.
    """

    def __init__(self) -> None:
        self._strategies: dict[str, TradingStrategy] = {}

    def register(self, strategy: TradingStrategy) -> None:
        """Register `strategy` under its `name()`, replacing any prior strategy with
        that name."""
        self._strategies[strategy.name()] = strategy

    def unregister(self, name: str) -> None:
        """Remove the strategy registered as `name`, if any (no-op otherwise)."""
        self._strategies.pop(name, None)

    def get(self, name: str) -> TradingStrategy | None:
        """Return the strategy registered as `name`, or `None` if there isn't one."""
        return self._strategies.get(name)

    def evaluate(self, context: StrategyContext) -> list[StrategyEvaluation]:
        """Run every registered strategy whose `supports()` matches `context`'s
        patterns, returning one `StrategyEvaluation` per match -- unranked (see
        `StrategyEngine` for ranking). Strategies that don't support any pattern in
        `context.pattern_matches` are excluded entirely, not scored at zero."""
        evaluations = []
        for strategy in self._strategies.values():
            if strategy.supports(context.pattern_matches):
                evaluations.append(strategy.evaluate(context))
        return evaluations

    def list(self) -> list[TradingStrategy]:
        """Every registered strategy, in registration order.

        Defined after `evaluate()` in this file deliberately: once a method named
        `list` exists in this class's namespace, any `list[...]` annotation appearing
        *later* in the same class body would resolve to this method, not the
        builtin -- Python evaluates annotations against the enclosing scope at class-
        definition time, and a class body's own bindings shadow builtins as soon as
        they're assigned.
        """
        return list(self._strategies.values())


def build_strategy_registry(settings: StrategySettings | None = None) -> StrategyRegistry:
    """Build a `StrategyRegistry` with the full Sprint 6 strategy library registered,
    with thresholds resolved from `settings` (defaults to `get_settings().strategy`).

    The one place that knows about all five strategies -- `StrategyEngine` itself
    doesn't, and adding a sixth strategy means adding one line here, not touching the
    engine or registry classes.
    """
    resolved = settings if settings is not None else get_settings().strategy
    registry = StrategyRegistry()
    for strategy in (
        GapAndGoStrategy.from_settings(resolved),
        BullFlagStrategy.from_settings(resolved),
        VwapBounceStrategy.from_settings(resolved),
        OrbStrategy.from_settings(resolved),
        EmaPullbackStrategy.from_settings(resolved),
    ):
        registry.register(strategy)
    return registry
