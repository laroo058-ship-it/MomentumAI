from app.risk.models import PositionSizeRequest, SizingMethod
from app.risk.position_sizer import PositionSizer
from app.risk.settings import RiskSettings


def test_worked_example_from_the_spec() -> None:
    # Account $25,000, Risk 1%, Entry 5.40, Stop 5.10 -> 833 shares, $249.90 total risk.
    sizer = PositionSizer()
    request = PositionSizeRequest(
        entry_price=5.40, stop_price=5.10, account_size=25_000.0, risk_pct=1.0
    )

    result = sizer.size(request)

    assert result.shares == 833
    assert round(result.risk_per_share, 2) == 0.30
    assert round(result.total_risk, 2) == 249.90
    assert result.warnings == []


def test_position_value_is_shares_times_entry_price() -> None:
    sizer = PositionSizer()
    request = PositionSizeRequest(
        entry_price=5.40, stop_price=5.10, account_size=25_000.0, risk_pct=1.0
    )

    result = sizer.size(request)

    assert round(result.position_value, 2) == round(833 * 5.40, 2)


def test_fixed_dollar_risk_sizes_from_the_dollar_amount_directly() -> None:
    sizer = PositionSizer()
    request = PositionSizeRequest(
        method=SizingMethod.FIXED_DOLLAR_RISK,
        entry_price=5.40,
        stop_price=5.10,
        fixed_risk_amount=250.0,
    )

    result = sizer.size(request)

    assert result.shares == 833


def test_stop_at_or_above_entry_yields_zero_shares_with_a_warning() -> None:
    sizer = PositionSizer()
    request = PositionSizeRequest(
        entry_price=5.40, stop_price=5.40, account_size=25_000.0, risk_pct=1.0
    )

    result = sizer.size(request)

    assert result.shares == 0
    assert result.total_risk == 0.0
    assert result.position_value == 0.0
    assert "Stop must be below entry -- risk per share is not positive" in result.warnings


def test_stop_above_entry_yields_zero_shares_with_a_warning() -> None:
    sizer = PositionSizer()
    request = PositionSizeRequest(
        entry_price=5.40, stop_price=6.00, account_size=25_000.0, risk_pct=1.0
    )

    result = sizer.size(request)

    assert result.shares == 0


def test_max_shares_cap_binds_and_warns() -> None:
    sizer = PositionSizer(settings=RiskSettings(max_shares=500))
    request = PositionSizeRequest(
        entry_price=5.40, stop_price=5.10, account_size=25_000.0, risk_pct=1.0
    )

    result = sizer.size(request)

    assert result.shares == 500
    assert round(result.total_risk, 2) == 150.0
    assert "Capped by max_shares (500)" in result.warnings


def test_max_shares_cap_is_a_no_op_when_not_binding() -> None:
    sizer = PositionSizer(settings=RiskSettings(max_shares=10_000))
    request = PositionSizeRequest(
        entry_price=5.40, stop_price=5.10, account_size=25_000.0, risk_pct=1.0
    )

    result = sizer.size(request)

    assert result.shares == 833
    assert result.warnings == []


def test_max_position_value_cap_binds_and_warns() -> None:
    sizer = PositionSizer(settings=RiskSettings(max_position_value=1_000.0))
    request = PositionSizeRequest(
        entry_price=5.40, stop_price=5.10, account_size=25_000.0, risk_pct=1.0
    )

    result = sizer.size(request)

    # 1000 / 5.40 = 185.18... -> floor 185 shares
    assert result.shares == 185
    assert result.position_value <= 1_000.0
    assert "Capped by max_position_value ($1,000.00)" in result.warnings


def test_both_caps_apply_the_tighter_one() -> None:
    sizer = PositionSizer(settings=RiskSettings(max_shares=500, max_position_value=1_000.0))
    request = PositionSizeRequest(
        entry_price=5.40, stop_price=5.10, account_size=25_000.0, risk_pct=1.0
    )

    result = sizer.size(request)

    assert result.shares == 185
    assert "Capped by max_shares (500)" in result.warnings
    assert "Capped by max_position_value ($1,000.00)" in result.warnings


def test_percent_risk_scales_with_account_size() -> None:
    sizer = PositionSizer()
    small = sizer.size(
        PositionSizeRequest(entry_price=5.40, stop_price=5.10, account_size=10_000.0, risk_pct=1.0)
    )
    large = sizer.size(
        PositionSizeRequest(entry_price=5.40, stop_price=5.10, account_size=50_000.0, risk_pct=1.0)
    )
    assert large.shares > small.shares


def test_defaults_to_uncapped_risk_settings_when_none_passed() -> None:
    sizer = PositionSizer()
    request = PositionSizeRequest(
        entry_price=5.40, stop_price=5.10, account_size=25_000.0, risk_pct=1.0
    )

    result = sizer.size(request)

    assert result.warnings == []
