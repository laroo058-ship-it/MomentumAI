from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.core.schemas.regime import RegimeType
from app.decision.models import Target


class DecisionRecord(BaseModel):
    """One candidate's final, explainable trade-or-not decision -- an idea/plan only,
    never an order. `DecisionEngine.decide()` is the only producer.

    `entry`/`stop`/`targets` are `None`/empty whenever any gate in `DecisionEngine`
    fails (missing price, confidence below threshold, bearish regime -- long-only) --
    `warnings` always says which. `reasons`/`warnings` are plain strings: `reasons`
    carries forward the `ConfidenceResult` that produced this record's own fired
    `ConfidenceReason` labels (plus any regime-driven note), `warnings` carries forward
    its warnings plus any of this engine's own gates that fired.
    """

    model_config = ConfigDict(frozen=True)

    symbol: str
    strategy: str
    confidence: float
    market_regime: RegimeType
    entry: float | None
    stop: float | None
    targets: list[Target] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    timestamp: datetime
