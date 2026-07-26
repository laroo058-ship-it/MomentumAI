from datetime import datetime

import pytest
from pydantic import ValidationError

from app.patterns.context import PatternContext

NOW = datetime(2026, 7, 23, 10, 0)


def test_pattern_context_defaults_bars_and_indicators() -> None:
    context = PatternContext(symbol="AAPL", timestamp=NOW)
    assert context.bars == []
    assert context.intraday_bars == []
    assert context.price is None
    assert context.indicators is None


def test_pattern_context_is_immutable() -> None:
    context = PatternContext(symbol="AAPL", timestamp=NOW)
    with pytest.raises(ValidationError):
        context.price = 10.0  # type: ignore[misc]
