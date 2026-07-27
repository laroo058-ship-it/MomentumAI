from app.risk.models import PositionSize, PositionSizeRequest, SizingMethod
from app.risk.settings import RiskSettings


class PositionSizer:
    """Suggests a share count from risk parameters -- a sizing suggestion only, never
    an order, and no broker/execution integration of any kind.

    Two ways to size (`PositionSizeRequest.method`):

    - **Percent Risk** -- risk budget = `account_size * (risk_pct / 100)`.
    - **Fixed Dollar Risk** -- risk budget = `fixed_risk_amount`, given directly.

    Either way: `risk_per_share = entry_price - stop_price`, and the raw share count
    is `floor(risk budget / risk_per_share)` -- long-only, same convention as
    `TradePlannerStage`/`DecisionEngine` (a stop at or above entry yields 0 shares and
    a warning, not a negative/short position). That raw count is then capped by
    `RiskSettings.max_shares` and `RiskSettings.max_position_value` (both `None` --
    uncapped -- by default), whichever binds tighter; either cap firing adds a
    `PositionSize.warnings` entry explaining why `shares` differs from the raw,
    risk-only count.
    """

    def __init__(self, *, settings: RiskSettings | None = None) -> None:
        self._settings = settings if settings is not None else RiskSettings()

    def size(self, request: PositionSizeRequest) -> PositionSize:
        """Suggest a capped, risk-based share count for `request`."""
        risk_per_share = request.entry_price - request.stop_price
        if risk_per_share <= 0:
            return PositionSize(
                shares=0,
                risk_per_share=risk_per_share,
                total_risk=0.0,
                position_value=0.0,
                warnings=["Stop must be below entry -- risk per share is not positive"],
            )

        risk_budget = self._risk_budget(request)
        shares = max(0, int(risk_budget / risk_per_share))
        warnings: list[str] = []

        max_shares = self._settings.max_shares
        if max_shares is not None and shares > max_shares:
            shares = max_shares
            warnings.append(f"Capped by max_shares ({max_shares})")

        max_position_value = self._settings.max_position_value
        if max_position_value is not None and shares * request.entry_price > max_position_value:
            shares = min(shares, int(max_position_value / request.entry_price))
            warnings.append(f"Capped by max_position_value (${max_position_value:,.2f})")

        return PositionSize(
            shares=shares,
            risk_per_share=risk_per_share,
            total_risk=shares * risk_per_share,
            position_value=shares * request.entry_price,
            warnings=warnings,
        )

    @staticmethod
    def _risk_budget(request: PositionSizeRequest) -> float:
        if request.method is SizingMethod.FIXED_DOLLAR_RISK:
            assert request.fixed_risk_amount is not None  # enforced by the request validator
            return request.fixed_risk_amount
        assert request.account_size is not None and request.risk_pct is not None
        return request.account_size * (request.risk_pct / 100.0)
