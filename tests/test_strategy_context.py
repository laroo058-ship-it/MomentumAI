from datetime import datetime

import pytest
from pydantic import ValidationError

from app.config.profiles import DEFAULT_PROFILE
from app.config.settings import RiskSettings
from app.core.schemas.regime import RegimeType
from app.strategy.context import StrategyContext
from tests.conftest import make_confidence_result, make_decision_record, make_pattern_match


def test_constructs_with_all_fields() -> None:
    decision = make_decision_record()
    confidence = make_confidence_result()
    match = make_pattern_match()

    context = StrategyContext(
        decision=decision,
        pattern_matches=[match],
        confidence=confidence,
        market_regime=RegimeType.BULL,
        research_profile=DEFAULT_PROFILE,
        timestamp=datetime(2026, 7, 23, 10, 0),
    )

    assert context.decision is decision
    assert context.pattern_matches == [match]
    assert context.confidence is confidence
    assert context.market_regime is RegimeType.BULL
    assert context.research_profile is DEFAULT_PROFILE


def test_risk_settings_defaults_uncapped() -> None:
    context = StrategyContext(
        decision=make_decision_record(),
        confidence=make_confidence_result(),
        market_regime=RegimeType.BULL,
        research_profile=DEFAULT_PROFILE,
        timestamp=datetime(2026, 7, 23, 10, 0),
    )

    assert context.risk_settings == RiskSettings()


def test_pattern_matches_defaults_empty() -> None:
    context = StrategyContext(
        decision=make_decision_record(),
        confidence=make_confidence_result(),
        market_regime=RegimeType.BULL,
        research_profile=DEFAULT_PROFILE,
        timestamp=datetime(2026, 7, 23, 10, 0),
    )

    assert context.pattern_matches == []


def test_is_frozen() -> None:
    context = StrategyContext(
        decision=make_decision_record(),
        confidence=make_confidence_result(),
        market_regime=RegimeType.BULL,
        research_profile=DEFAULT_PROFILE,
        timestamp=datetime(2026, 7, 23, 10, 0),
    )

    with pytest.raises(ValidationError):
        context.market_regime = RegimeType.BEAR  # type: ignore[misc]
