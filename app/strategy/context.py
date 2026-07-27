from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.confidence.models import ConfidenceResult
from app.config.profiles import ResearchProfile
from app.config.settings import RiskSettings
from app.core.schemas.regime import RegimeType
from app.decision.record import DecisionRecord
from app.patterns.models import PatternMatch


class StrategyContext(BaseModel):
    """Everything a `TradingStrategy.evaluate()` needs for one symbol at one point in
    time -- the Strategy Evaluation Engine's equivalent of `app.patterns.PatternContext`.

    `market_regime` mirrors `decision.market_regime` -- kept as its own field (Sprint 6
    names it as a distinct input) rather than making every strategy reach into
    `context.decision.market_regime` itself. `research_profile` is informational only
    here, same as `TradingStrategy.required_profile()`: a strategy's suitability is
    never gated on which profile screened the candidate in, only explained in terms of
    it -- Research Profiles remain configuration-only (see `docs/CORE_SPEC.md`'s
    Configuration Philosophy). `risk_settings` isn't one of the five inputs Sprint 6
    names explicitly, but every placeholder strategy's `trade_plan()` delegates to the
    existing `TradePlanner` rather than recomputing entry/stop/target math, and
    `TradePlanner.plan()` requires one -- defaulting it here keeps `StrategyContext`
    constructible without every caller resolving `RiskSettings` by hand.
    """

    model_config = ConfigDict(frozen=True)

    decision: DecisionRecord
    pattern_matches: list[PatternMatch] = Field(default_factory=list)
    confidence: ConfidenceResult
    market_regime: RegimeType
    research_profile: ResearchProfile
    risk_settings: RiskSettings = Field(default_factory=RiskSettings)
    timestamp: datetime
