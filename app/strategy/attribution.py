from app.research.feature_attribution import Feature, FeatureAttribution, FeatureContribution
from app.strategy.context import StrategyContext
from app.strategy.models import StrategyEvaluation


def build_strategy_attribution(
    evaluation: StrategyEvaluation, context: StrategyContext
) -> FeatureAttribution:
    """Extend `app.research.feature_attribution` with a `StrategyEvaluation`'s own
    machine-readable contribution breakdown.

    Reuses the exact `Feature`/`FeatureContribution`/`FeatureAttribution` models
    Sprint 5 built -- extended with three new `Feature` members (`CONFIDENCE`,
    `RESEARCH_PROFILE`, `TRADE_PLANNER`) -- rather than inventing a parallel
    structure. Built entirely from an already-computed `StrategyEvaluation` plus the
    `StrategyContext` that produced it; never recomputes pattern/confidence/trade-plan
    math. `RESEARCH_PROFILE`'s `contribution` is always `0.0`, same convention as
    `MARKET_REGIME` in `app.research.feature_attribution`: it's reported for
    explainability, never as a suitability factor (Research Profiles are
    configuration-only, per `docs/CORE_SPEC.md`).
    """
    pattern_names = ", ".join(match.pattern_name for match in context.pattern_matches) or "none"
    contributions = [
        FeatureContribution(
            feature=Feature.PATTERN,
            contribution=evaluation.suitability,
            explanation=f"Pattern matches considered: {pattern_names}",
        ),
        FeatureContribution(
            feature=Feature.CONFIDENCE,
            contribution=context.confidence.confidence,
            explanation=f"ConfidenceResult grade {context.confidence.grade.value}",
        ),
        FeatureContribution(
            feature=Feature.RESEARCH_PROFILE,
            contribution=0.0,
            explanation=(
                f"Screened under research profile '{context.research_profile.name}' "
                "(configuration only, not a suitability factor)"
            ),
        ),
        FeatureContribution(
            feature=Feature.MARKET_REGIME,
            contribution=0.0,
            explanation=f"Market regime observed: {context.market_regime.value}",
        ),
        _trade_planner_contribution(evaluation),
    ]
    return FeatureAttribution(
        symbol=context.decision.symbol, contributions=contributions, timestamp=evaluation.timestamp
    )


def _trade_planner_contribution(evaluation: StrategyEvaluation) -> FeatureContribution:
    plan = evaluation.trade_plan
    if plan is None:
        return FeatureContribution(
            feature=Feature.TRADE_PLANNER,
            contribution=0.0,
            explanation="No trade plan produced (decision withheld entry)",
        )
    if plan.expected_r is None:
        return FeatureContribution(
            feature=Feature.TRADE_PLANNER,
            contribution=0.0,
            explanation="Trade plan has no expected R (decision has no targets)",
        )
    return FeatureContribution(
        feature=Feature.TRADE_PLANNER,
        contribution=plan.expected_r,
        explanation=f"Expected R {plan.expected_r:.2f}",
    )
