from pydantic import BaseModel, ConfigDict


class Stock(BaseModel):
    """Static identity/reference data for a tradable symbol."""

    model_config = ConfigDict(frozen=True)

    symbol: str
    name: str
    exchange: str
    sector: str | None = None
