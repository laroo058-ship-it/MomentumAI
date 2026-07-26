from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.trade_planner.models import TradePlan


class StrategyEvaluation(BaseModel):
    """One `TradingStrategy`'s explainable verdict for a symbol's current setup.

    `suitability` (0-100) is how well the *current setup* fits this specific
    strategy's playbook (pattern presence + regime alignment); `confidence` (0-100)
    is passed straight through from the `ConfidenceResult` that produced this
    evaluation's `StrategyContext` -- a strategy never recomputes it, only reports
    what it was. `reasons`/`warnings` are the explainability surface (never an opaque
    score): every factor `StrategyEngine`'s ranking uses -- `suitability`,
    `confidence`, and `trade_plan.expected_r` as the risk-adjusted tiebreaker -- is a
    plain visible field here, not hidden inside a composite number.
    """

    model_config = ConfigDict(frozen=True)

    strategy_name: str
    confidence: float
    suitability: float
    reasons: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    trade_plan: TradePlan | None
    timestamp: datetime
