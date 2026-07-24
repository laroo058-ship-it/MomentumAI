from enum import StrEnum

from pydantic import BaseModel, ConfigDict, field_validator


class RegimeType(StrEnum):
    """The set of market regimes the engine can classify a price series into."""

    BULL = "bull"
    BEAR = "bear"
    SIDEWAYS = "sideways"
    HIGH_VOLATILITY = "high_volatility"


class RegimeInput(BaseModel):
    """A price series to be classified into a market regime."""

    model_config = ConfigDict(frozen=True)

    symbol: str
    prices: list[float]

    @field_validator("prices")
    @classmethod
    def _validate_prices(cls, value: list[float]) -> list[float]:
        if len(value) < 2:
            raise ValueError("prices must contain at least two data points")
        if any(price <= 0 for price in value):
            raise ValueError("prices must all be positive")
        return value


class RegimeResult(BaseModel):
    """The outcome of classifying a market regime."""

    model_config = ConfigDict(frozen=True)

    symbol: str
    regime: RegimeType
    confidence: float
    metrics: dict[str, float]
