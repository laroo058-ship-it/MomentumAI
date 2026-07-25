import pytest
from pydantic import ValidationError

from app.confidence.weights import ConfidenceWeights
from app.config.settings import ConfidenceSettings


def test_default_weights_match_confidence_settings_defaults() -> None:
    weights = ConfidenceWeights()
    settings_defaults = ConfidenceSettings()
    assert weights.model_dump() == settings_defaults.model_dump()


def test_from_settings_resolves_from_default_settings() -> None:
    weights = ConfidenceWeights.from_settings()
    assert weights.gap_threshold_pct == ConfidenceSettings().gap_threshold_pct


def test_from_settings_uses_passed_settings_override() -> None:
    custom_settings = ConfidenceSettings(gap_threshold_pct=10.0, gap_points=25.0)
    weights = ConfidenceWeights.from_settings(custom_settings)
    assert weights.gap_threshold_pct == 10.0
    assert weights.gap_points == 25.0


def test_weights_are_immutable() -> None:
    weights = ConfidenceWeights()
    with pytest.raises(ValidationError):
        weights.gap_points = 999.0  # type: ignore[misc]
