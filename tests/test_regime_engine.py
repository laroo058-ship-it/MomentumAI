import pytest
from pydantic import ValidationError

from app.core.schemas.regime import RegimeInput, RegimeType
from app.regime.engine import MarketRegimeEngine


@pytest.fixture
def engine() -> MarketRegimeEngine:
    return MarketRegimeEngine()


def test_classifies_bull_trend(engine: MarketRegimeEngine) -> None:
    prices = [100.0 + i for i in range(20)]
    result = engine.classify(RegimeInput(symbol="TEST", prices=prices))
    assert result.regime is RegimeType.BULL
    assert 0.0 < result.confidence <= 1.0


def test_classifies_bear_trend(engine: MarketRegimeEngine) -> None:
    prices = [120.0 - i for i in range(20)]
    result = engine.classify(RegimeInput(symbol="TEST", prices=prices))
    assert result.regime is RegimeType.BEAR


def test_classifies_sideways(engine: MarketRegimeEngine) -> None:
    prices = [100, 100.5, 99.7, 100.2, 99.9, 100.1, 100.0]
    result = engine.classify(RegimeInput(symbol="TEST", prices=prices))
    assert result.regime is RegimeType.SIDEWAYS


def test_classifies_high_volatility(engine: MarketRegimeEngine) -> None:
    prices = [100, 130, 80, 140, 70, 150, 60]
    result = engine.classify(RegimeInput(symbol="TEST", prices=prices))
    assert result.regime is RegimeType.HIGH_VOLATILITY


def test_rejects_non_positive_prices() -> None:
    with pytest.raises(ValueError):
        RegimeInput(symbol="TEST", prices=[100, -5, 102])


def test_rejects_too_short_series() -> None:
    with pytest.raises(ValueError):
        RegimeInput(symbol="TEST", prices=[100.0])


def test_input_is_immutable(engine: MarketRegimeEngine) -> None:
    data = RegimeInput(symbol="TEST", prices=[100.0, 101.0])
    with pytest.raises(ValidationError):
        data.symbol = "OTHER"  # type: ignore[misc]
