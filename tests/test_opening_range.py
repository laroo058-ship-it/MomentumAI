from app.indicators.opening_range import (
    compute_opening_range,
    is_opening_range_breakdown,
    is_opening_range_breakout,
)
from tests.conftest import make_intraday_bar


def test_computes_high_low_of_first_n_minutes() -> None:
    bars = [
        make_intraday_bar("2026-07-23T09:29:00", open=9, high=9.5, low=8.5, close=9.0, volume=100),
        make_intraday_bar(
            "2026-07-23T09:30:00", open=10, high=10.5, low=9.9, close=10.2, volume=200
        ),
        make_intraday_bar(
            "2026-07-23T09:33:00", open=10.2, high=11.0, low=10.0, close=10.8, volume=200
        ),
        make_intraday_bar(
            "2026-07-23T09:36:00", open=10.8, high=12.0, low=10.7, close=11.5, volume=200
        ),
    ]
    # window is [9:30, 9:35) with minutes=5 -- excludes the 9:29 premarket bar and the 9:36 bar
    opening_range = compute_opening_range(bars, minutes=5)

    assert opening_range is not None
    assert opening_range.high == 11.0
    assert opening_range.low == 9.9


def test_returns_none_without_bars_in_the_window() -> None:
    bars = [
        make_intraday_bar("2026-07-23T09:00:00", open=9, high=9.5, low=8.5, close=9.0, volume=100)
    ]
    assert compute_opening_range(bars, minutes=5) is None


def test_returns_none_with_no_bars_at_all() -> None:
    assert compute_opening_range([], minutes=5) is None


def test_is_opening_range_breakout_and_breakdown() -> None:
    bars = [
        make_intraday_bar(
            "2026-07-23T09:30:00", open=10, high=10.5, low=9.9, close=10.2, volume=200
        ),
    ]
    opening_range = compute_opening_range(bars, minutes=5)
    assert opening_range is not None

    assert is_opening_range_breakout(opening_range, 11.0) is True
    assert is_opening_range_breakout(opening_range, 10.0) is False
    assert is_opening_range_breakdown(opening_range, 9.0) is True
    assert is_opening_range_breakdown(opening_range, 10.0) is False
