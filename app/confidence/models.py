from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ConfidenceReason(BaseModel):
    """One factor's positive contribution to a `ConfidenceResult` -- explainable, not
    a black box, in the same spirit as `app.core.schemas.watchlist.ScoreReason`.

    `points` is always > 0 -- deductions/cautions are surfaced as plain-string
    `ConfidenceResult.warnings` instead of negative-point reasons, so "every point
    awarded" (the rule this engine is built around) unambiguously means every entry
    in `reasons`.
    """

    model_config = ConfigDict(frozen=True)

    label: str
    points: float

    @field_validator("points")
    @classmethod
    def _points_must_be_positive(cls, points: float) -> float:
        if points <= 0:
            raise ValueError("ConfidenceReason.points must be > 0 -- use warnings for deductions")
        return points


class ConfidenceGrade(StrEnum):
    """A letter grade bucketed from a `ConfidenceResult.confidence` score.

    Cutoffs are config-driven (`ConfidenceWeights.grade_*_min`), not hardcoded here --
    this enum only names the buckets.
    """

    A = "A"
    B = "B"
    C = "C"
    D = "D"
    F = "F"


class ConfidenceResult(BaseModel):
    """The Confidence Engine's explainable output for one symbol.

    `score` is the raw, unclamped sum of every awarded `ConfidenceReason.points` --
    useful for debugging/tuning weights, since it isn't hidden by clamping. `confidence`
    is `score` clamped to `[0, 100]`, the number to actually compare candidates by.
    `grade` is `confidence` bucketed into a letter grade. `warnings` are cautionary,
    human-readable flags (e.g. "Weak Market Breadth") that don't carry their own point
    value -- they explain why `confidence` might be lower than `reasons` alone would
    suggest, without pretending a deduction is as precise as an awarded point.
    """

    model_config = ConfigDict(frozen=True)

    symbol: str
    score: float
    confidence: float
    grade: ConfidenceGrade
    reasons: list[ConfidenceReason] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    timestamp: datetime
