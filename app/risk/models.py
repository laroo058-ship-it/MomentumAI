from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SizingMethod(StrEnum):
    """How `PositionSizer` derives the dollar risk budget for a request."""

    PERCENT_RISK = "percent_risk"
    FIXED_DOLLAR_RISK = "fixed_dollar_risk"


class PositionSizeRequest(BaseModel):
    """One typed request to `PositionSizer.size()` -- never loose args.

    Which fields are required depends on `method`: `PERCENT_RISK` needs
    `account_size` and `risk_pct` (a **percentage**, e.g. `1.0` means 1% -- not a
    fraction like `ScannerSettings.trade_risk_pct_per_trade`); `FIXED_DOLLAR_RISK`
    needs `fixed_risk_amount` instead and ignores `account_size`/`risk_pct` entirely.
    Validated at construction, not at sizing time.
    """

    model_config = ConfigDict(frozen=True)

    method: SizingMethod = SizingMethod.PERCENT_RISK
    entry_price: float
    stop_price: float
    account_size: float | None = None
    risk_pct: float | None = None
    fixed_risk_amount: float | None = None

    @model_validator(mode="after")
    def _validate_method_fields(self) -> "PositionSizeRequest":
        if self.method is SizingMethod.PERCENT_RISK:
            if self.account_size is None or self.risk_pct is None:
                raise ValueError("account_size and risk_pct are required when method=PERCENT_RISK")
        elif self.fixed_risk_amount is None:
            raise ValueError("fixed_risk_amount is required when method=FIXED_DOLLAR_RISK")
        return self


class PositionSize(BaseModel):
    """`PositionSizer.size()`'s explainable output -- a sizing suggestion, never an
    order. `warnings` explains any gap between the raw risk-based share count and
    `shares` -- e.g. a `max_shares`/`max_position_value` cap kicking in, or a stop
    that isn't below entry -- so a capped/zeroed result is never a silent surprise.
    """

    model_config = ConfigDict(frozen=True)

    shares: int
    risk_per_share: float
    total_risk: float
    position_value: float
    warnings: list[str] = Field(default_factory=list)
