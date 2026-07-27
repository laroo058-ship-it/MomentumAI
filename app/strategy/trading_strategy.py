"""The Strategy Evaluation Engine's plugin interface.

Deliberately not named `base.py`/`Strategy`, even though the Sprint 6 spec that
introduced this module asked for `app/strategy/base.py`. Those names are already
taken by Sprint 2's `Strategy`/`MomentumWindowStrategy` (`app/strategy/base.py`) -- a
market-session trading-window gate ("can I trade *right now*, given the session?"),
a genuinely different concept from this module's "which trade-setup archetype best
fits the current pattern/confidence/regime context?". They're kept in the same
`app.strategy` package (both are, loosely, "trading strategies") but in separate
files so `app/strategy/__init__.py` can keep re-exporting only the Sprint 2 names --
existing low-tier consumers (`app.watchlist`, `app.main`'s `can_trade` wiring)
importing from the package itself never pull in this module's much heavier
dependency chain (confidence/decision/patterns/trade_planner). Callers of *this*
interface import from `app.strategy.trading_strategy`/`.engine`/`.registry` directly.
See `docs/CORE_SPEC.md`'s Package Responsibilities table and
`docs/ROADMAP.md`'s Sprint 6 section for the full reasoning.
"""

from abc import ABC, abstractmethod

from app.core.schemas.regime import RegimeType
from app.patterns.models import PatternMatch
from app.strategy.context import StrategyContext
from app.strategy.models import StrategyEvaluation
from app.trade_planner.models import TradePlan
from app.trade_planner.planner import TradePlanner


class TradingStrategy(ABC):
    """One pattern-based trade-setup archetype -- a plugin `StrategyRegistry` runs
    against a `StrategyContext`, evaluating whether *this* approach fits a symbol's
    current setup and how well.

    Never re-implements pattern detection: `supports()`/`required_patterns()` only
    check `PatternMatch.pattern_name`s a `PatternEngine` already produced. Never
    recomputes entry/stop/target math: `trade_plan()` delegates to the existing
    `TradePlanner`. Never gates on a `ResearchProfile`: `required_profile()` is
    informational only (see `StrategyContext`'s docstring).
    """

    @abstractmethod
    def name(self) -> str:
        """This strategy's stable, registry-unique name."""

    @abstractmethod
    def required_patterns(self) -> list[str]:
        """The `PatternMatch.pattern_name`s this strategy looks for."""

    @abstractmethod
    def required_market_regime(self) -> RegimeType | None:
        """The `RegimeType` this strategy's playbook assumes, or `None` if
        regime-agnostic."""

    @abstractmethod
    def required_profile(self) -> str | None:
        """A `ResearchProfile.name` this strategy was designed around, or `None` if
        profile-agnostic. Informational only -- never used to gate whether this
        strategy matches, keeping Research Profiles configuration-only."""

    @abstractmethod
    def supports(self, patterns: list[PatternMatch]) -> bool:
        """Whether `patterns` contains at least one match this strategy cares about --
        the cheap filter `StrategyRegistry.evaluate()` applies before calling
        `evaluate()`."""

    @abstractmethod
    def evaluate(self, context: StrategyContext) -> StrategyEvaluation:
        """Score how well `context`'s current setup fits this strategy."""

    @abstractmethod
    def trade_plan(self, context: StrategyContext) -> TradePlan | None:
        """This strategy's `TradePlan` for `context`, or `None` if `context.decision`
        has no entry (a withheld/`NO_TRADE` decision)."""


class SinglePatternStrategy(TradingStrategy):
    """Shared implementation for a strategy built around exactly one `PatternMatch` --
    all five of Sprint 6's initial library are this shape.

    Concrete subclasses set the three class attributes below; `name()`/`supports()`/
    `evaluate()`/`trade_plan()` are implemented once, here, so adding a sixth
    single-pattern strategy is a five-line subclass, not another copy of this logic.
    `PREFERRED_REGIME = RegimeType.BULL` for every strategy shipped in Sprint 6,
    reflecting this platform's long-only, momentum-focused scope end to end -- a
    documented placeholder assumption (see `docs/ROADMAP.md`'s Engineering Review),
    not a tuned/backtested rule.
    """

    STRATEGY_NAME: str
    PATTERN_NAME: str
    PREFERRED_REGIME: RegimeType | None = RegimeType.BULL

    def __init__(self, *, regime_mismatch_penalty: float = 30.0) -> None:
        self._regime_mismatch_penalty = regime_mismatch_penalty

    def name(self) -> str:
        return self.STRATEGY_NAME

    def required_patterns(self) -> list[str]:
        return [self.PATTERN_NAME]

    def required_market_regime(self) -> RegimeType | None:
        return self.PREFERRED_REGIME

    def required_profile(self) -> str | None:
        return None

    def supports(self, patterns: list[PatternMatch]) -> bool:
        return any(match.pattern_name == self.PATTERN_NAME for match in patterns)

    def _matching_pattern(self, patterns: list[PatternMatch]) -> PatternMatch | None:
        for match in patterns:
            if match.pattern_name == self.PATTERN_NAME:
                return match
        return None

    def evaluate(self, context: StrategyContext) -> StrategyEvaluation:
        match = self._matching_pattern(context.pattern_matches)
        reasons: list[str] = []
        warnings: list[str] = []

        if match is not None:
            reasons.append(
                f"Matches {match.pattern_name} pattern (confidence {match.confidence:.0f})"
            )
            reasons.extend(match.reasons)
            warnings.extend(match.warnings)
            suitability = match.confidence
        else:
            warnings.append(f"No {self.PATTERN_NAME} pattern match in context")
            suitability = 0.0

        if self.PREFERRED_REGIME is not None:
            if context.market_regime == self.PREFERRED_REGIME:
                reasons.append(f"Market regime {context.market_regime.value} matches strategy")
            else:
                warnings.append(
                    f"Market regime {context.market_regime.value} does not match this "
                    f"strategy's preferred {self.PREFERRED_REGIME.value} regime"
                )
                suitability = max(0.0, suitability - self._regime_mismatch_penalty)

        reasons.append(f"Screened under research profile '{context.research_profile.name}'")
        reasons.extend(context.decision.reasons)
        warnings.extend(context.decision.warnings)

        return StrategyEvaluation(
            strategy_name=self.STRATEGY_NAME,
            confidence=context.confidence.confidence,
            suitability=suitability,
            reasons=reasons,
            warnings=warnings,
            trade_plan=self.trade_plan(context),
            timestamp=context.timestamp,
        )

    def trade_plan(self, context: StrategyContext) -> TradePlan | None:
        if context.decision.entry is None:
            return None
        match = self._matching_pattern(context.pattern_matches)
        return TradePlanner().plan(
            context.decision,
            match,
            context.confidence,
            context.risk_settings,
            now=context.timestamp,
        )
