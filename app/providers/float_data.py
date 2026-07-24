from abc import ABC, abstractmethod
from datetime import date

from pydantic import BaseModel, ConfigDict


class FloatData(BaseModel):
    """Share float and shares-outstanding figures for a symbol."""

    model_config = ConfigDict(frozen=True)

    symbol: str
    shares_float: int
    shares_outstanding: int
    as_of: date


class FloatDataProvider(ABC):
    """Supplies share float / shares-outstanding data for a symbol."""

    @abstractmethod
    def get_float(self, symbol: str) -> FloatData:
        """Return the latest float data for `symbol`."""


class NullFloatDataProvider(FloatDataProvider):
    """Placeholder used until a real float-data source is chosen."""

    def get_float(self, symbol: str) -> FloatData:
        raise NotImplementedError("No float data provider is configured yet.")
