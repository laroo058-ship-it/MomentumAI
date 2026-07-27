from datetime import datetime

import pytest
from pydantic import ValidationError

from app.core.schemas.regime import RegimeType
from app.journal.trade import JournalEntry, JournalStatus
from tests.conftest import make_indicator_snapshot


def test_journal_status_has_planned_and_no_trade() -> None:
    assert {status.value for status in JournalStatus} == {"planned", "no_trade"}


def test_journal_entry_defaults_targets_reasons_and_warnings_to_empty() -> None:
    entry = JournalEntry(
        timestamp=datetime(2026, 7, 23, 10, 0),
        ticker="AAPL",
        score=80.0,
        confidence=80.0,
        strategy="MomentumWindowStrategy",
        market_regime=RegimeType.BULL,
        entry=10.0,
        stop=9.7,
        indicators=make_indicator_snapshot(),
        status=JournalStatus.PLANNED,
    )
    assert entry.targets == []
    assert entry.reasons == []
    assert entry.warnings == []


def test_journal_entry_is_immutable() -> None:
    entry = JournalEntry(
        timestamp=datetime(2026, 7, 23, 10, 0),
        ticker="AAPL",
        score=80.0,
        confidence=80.0,
        strategy="MomentumWindowStrategy",
        market_regime=RegimeType.BULL,
        entry=10.0,
        stop=9.7,
        indicators=make_indicator_snapshot(),
        status=JournalStatus.PLANNED,
    )
    with pytest.raises(ValidationError):
        entry.ticker = "TSLA"  # type: ignore[misc]


def test_journal_entry_allows_none_entry_and_stop_for_no_trade() -> None:
    entry = JournalEntry(
        timestamp=datetime(2026, 7, 23, 10, 0),
        ticker="AAPL",
        score=0.0,
        confidence=0.0,
        strategy="MomentumWindowStrategy",
        market_regime=RegimeType.BEAR,
        entry=None,
        stop=None,
        indicators=make_indicator_snapshot(),
        warnings=["Bearish regime -- entry/stop/targets withheld (long-only)"],
        status=JournalStatus.NO_TRADE,
    )
    assert entry.entry is None
    assert entry.stop is None
