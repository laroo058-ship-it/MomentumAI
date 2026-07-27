from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class TradeSide(StrEnum):
    """Which side of the market a `Trade` idea is on."""

    BUY = "buy"
    SELL = "sell"


class Trade(BaseModel):
    """A trade idea/signal — not a broker order or execution record."""

    model_config = ConfigDict(frozen=True)

    symbol: str
    side: TradeSide
    quantity: int
    price: float
    stop_price: float | None = None
    target_price: float | None = None
    timestamp: datetime
    reason: str | None = None
