from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from app.core.schemas.indicators import IndicatorSnapshot
from app.core.schemas.regime import RegimeType
from app.decision.models import Target


class JournalStatus(StrEnum):
    """Whether a journaled decision came with an actionable plan or not.

    Derived automatically from `DecisionRecord.entry` -- `PLANNED` if a `DecisionEngine`
    gate let entry/stop/targets through, `NO_TRADE` if every gate withheld them (the
    `DecisionRecord.warnings` say why). No broker/execution integration means there's no
    `FILLED`/`CLOSED` status yet -- this only records the decision, not an outcome.
    """

    PLANNED = "planned"
    NO_TRADE = "no_trade"


class JournalEntry(BaseModel):
    """One archived `DecisionRecord` -- the Trade Journal's unit of record.

    Carries everything `TradeJournal.record()` needs from a `DecisionRecord` plus the
    `score`/`indicators` context that `DecisionRecord` itself doesn't (it only keeps the
    clamped `confidence`, and doesn't carry `IndicatorSnapshot` forward at all). Frozen,
    like every other record in this codebase -- a re-journaled ticker appends a new
    entry rather than mutating the old one, so the journal is a full history.
    """

    model_config = ConfigDict(frozen=True)

    timestamp: datetime
    ticker: str
    score: float
    confidence: float
    strategy: str
    market_regime: RegimeType
    entry: float | None
    stop: float | None
    targets: list[Target] = Field(default_factory=list)
    indicators: IndicatorSnapshot
    reasons: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    status: JournalStatus
