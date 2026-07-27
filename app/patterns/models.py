from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class PatternMatch(BaseModel):
    """One `PatternDetector`'s explainable verdict for a symbol at a point in time.

    Returned only when a pattern fires -- a detector that doesn't match returns `None`
    from `detect()` rather than a low-confidence `PatternMatch`, so every `PatternMatch`
    that exists represents an actual match. `confidence` is 0-100, the same scale as
    `ConfidenceResult`/`ScoreReason` elsewhere in this codebase, but is a per-pattern
    number scored by the detector itself -- not fed into `ConfidenceEngine`'s own score.
    """

    model_config = ConfigDict(frozen=True)

    symbol: str
    pattern_name: str
    confidence: float
    reasons: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    timestamp: datetime

    @field_validator("confidence")
    @classmethod
    def _confidence_in_range(cls, value: float) -> float:
        if not 0.0 <= value <= 100.0:
            raise ValueError("confidence must be between 0 and 100")
        return value
