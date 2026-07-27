from datetime import datetime

import pytest
from pydantic import ValidationError

from app.patterns.models import PatternMatch

NOW = datetime(2026, 7, 23, 10, 0)


def test_pattern_match_defaults_reasons_and_warnings_to_empty() -> None:
    match = PatternMatch(symbol="AAPL", pattern_name="bull_flag", confidence=80.0, timestamp=NOW)
    assert match.reasons == []
    assert match.warnings == []


def test_pattern_match_is_immutable() -> None:
    match = PatternMatch(symbol="AAPL", pattern_name="bull_flag", confidence=80.0, timestamp=NOW)
    with pytest.raises(ValidationError):
        match.confidence = 50.0  # type: ignore[misc]


def test_pattern_match_rejects_confidence_above_100() -> None:
    with pytest.raises(ValidationError):
        PatternMatch(symbol="AAPL", pattern_name="bull_flag", confidence=101.0, timestamp=NOW)


def test_pattern_match_rejects_confidence_below_0() -> None:
    with pytest.raises(ValidationError):
        PatternMatch(symbol="AAPL", pattern_name="bull_flag", confidence=-1.0, timestamp=NOW)


def test_pattern_match_accepts_boundary_confidence_values() -> None:
    PatternMatch(symbol="AAPL", pattern_name="bull_flag", confidence=0.0, timestamp=NOW)
    PatternMatch(symbol="AAPL", pattern_name="bull_flag", confidence=100.0, timestamp=NOW)
