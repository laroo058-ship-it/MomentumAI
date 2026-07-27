from datetime import datetime

import pytest
from pydantic import ValidationError

from app.confidence.models import ConfidenceGrade, ConfidenceReason, ConfidenceResult


def test_confidence_reason_rejects_zero_points() -> None:
    with pytest.raises(ValidationError):
        ConfidenceReason(label="No-op", points=0.0)


def test_confidence_reason_rejects_negative_points() -> None:
    with pytest.raises(ValidationError):
        ConfidenceReason(label="Deduction", points=-5.0)


def test_confidence_reason_accepts_positive_points() -> None:
    reason = ConfidenceReason(label="Above VWAP", points=10.0)
    assert reason.points == 10.0


def test_confidence_result_defaults_reasons_and_warnings_to_empty() -> None:
    result = ConfidenceResult(
        symbol="AAPL",
        score=0.0,
        confidence=0.0,
        grade=ConfidenceGrade.F,
        timestamp=datetime(2026, 7, 23, 10, 0),
    )
    assert result.reasons == []
    assert result.warnings == []


def test_confidence_result_is_immutable() -> None:
    result = ConfidenceResult(
        symbol="AAPL",
        score=50.0,
        confidence=50.0,
        grade=ConfidenceGrade.C,
        timestamp=datetime(2026, 7, 23, 10, 0),
    )
    with pytest.raises(ValidationError):
        result.confidence = 100.0  # type: ignore[misc]
