import pytest
from pydantic import ValidationError

from app.risk.models import PositionSize, PositionSizeRequest, SizingMethod


def test_percent_risk_request_requires_account_size_and_risk_pct() -> None:
    with pytest.raises(ValidationError):
        PositionSizeRequest(
            method=SizingMethod.PERCENT_RISK, entry_price=5.40, stop_price=5.10, risk_pct=1.0
        )


def test_percent_risk_request_accepts_account_size_and_risk_pct() -> None:
    request = PositionSizeRequest(
        method=SizingMethod.PERCENT_RISK,
        entry_price=5.40,
        stop_price=5.10,
        account_size=25_000.0,
        risk_pct=1.0,
    )
    assert request.account_size == 25_000.0


def test_fixed_dollar_risk_request_requires_fixed_risk_amount() -> None:
    with pytest.raises(ValidationError):
        PositionSizeRequest(
            method=SizingMethod.FIXED_DOLLAR_RISK, entry_price=5.40, stop_price=5.10
        )


def test_fixed_dollar_risk_request_accepts_fixed_risk_amount() -> None:
    request = PositionSizeRequest(
        method=SizingMethod.FIXED_DOLLAR_RISK,
        entry_price=5.40,
        stop_price=5.10,
        fixed_risk_amount=250.0,
    )
    assert request.fixed_risk_amount == 250.0


def test_default_method_is_percent_risk() -> None:
    request = PositionSizeRequest(
        entry_price=5.40, stop_price=5.10, account_size=25_000.0, risk_pct=1.0
    )
    assert request.method is SizingMethod.PERCENT_RISK


def test_request_is_immutable() -> None:
    request = PositionSizeRequest(
        entry_price=5.40, stop_price=5.10, account_size=25_000.0, risk_pct=1.0
    )
    with pytest.raises(ValidationError):
        request.entry_price = 6.0  # type: ignore[misc]


def test_position_size_defaults_warnings_to_empty() -> None:
    result = PositionSize(
        shares=833, risk_per_share=0.30, total_risk=249.90, position_value=4498.20
    )
    assert result.warnings == []


def test_position_size_is_immutable() -> None:
    result = PositionSize(
        shares=833, risk_per_share=0.30, total_risk=249.90, position_value=4498.20
    )
    with pytest.raises(ValidationError):
        result.shares = 1000  # type: ignore[misc]
