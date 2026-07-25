from datetime import datetime

import pytest
from pydantic import ValidationError

from app.core.schemas.regime import RegimeType
from app.decision.record import DecisionRecord


def test_decision_record_defaults_targets_reasons_and_warnings_to_empty() -> None:
    record = DecisionRecord(
        symbol="AAPL",
        strategy="MomentumWindowStrategy",
        confidence=0.0,
        market_regime=RegimeType.SIDEWAYS,
        entry=None,
        stop=None,
        timestamp=datetime(2026, 7, 23, 10, 0),
    )
    assert record.targets == []
    assert record.reasons == []
    assert record.warnings == []


def test_decision_record_is_immutable() -> None:
    record = DecisionRecord(
        symbol="AAPL",
        strategy="MomentumWindowStrategy",
        confidence=80.0,
        market_regime=RegimeType.BULL,
        entry=10.0,
        stop=9.7,
        timestamp=datetime(2026, 7, 23, 10, 0),
    )
    with pytest.raises(ValidationError):
        record.entry = 11.0  # type: ignore[misc]
