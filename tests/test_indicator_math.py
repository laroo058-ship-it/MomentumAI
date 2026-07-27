from app.core.indicator_math import compute_premarket_high, compute_rvol, compute_vwap
from tests.conftest import make_bar, make_intraday_bar


def test_compute_vwap_only_counts_regular_session_bars() -> None:
    bars = [
        make_intraday_bar("2026-07-22T09:00:00", open=9, high=9.5, low=8.5, close=9.0, volume=100),
        make_intraday_bar(
            "2026-07-22T09:31:00", open=10, high=10.4, low=9.9, close=10.2, volume=200
        ),
        make_intraday_bar(
            "2026-07-22T09:32:00", open=10.2, high=10.6, low=10.1, close=10.4, volume=200
        ),
    ]
    expected = (((10.4 + 9.9 + 10.2) / 3) * 200 + ((10.6 + 10.1 + 10.4) / 3) * 200) / 400

    assert compute_vwap(bars) == expected


def test_compute_vwap_is_none_without_session_bars() -> None:
    bars = [
        make_intraday_bar("2026-07-22T08:00:00", open=9, high=9.5, low=8.5, close=9.0, volume=100)
    ]
    assert compute_vwap(bars) is None


def test_compute_premarket_high_only_counts_bars_before_session_open() -> None:
    bars = [
        make_intraday_bar("2026-07-22T08:00:00", open=9, high=9.5, low=8.5, close=9.0, volume=100),
        make_intraday_bar(
            "2026-07-22T09:00:00", open=9.5, high=11.0, low=9.4, close=10.8, volume=150
        ),
        make_intraday_bar(
            "2026-07-22T09:31:00", open=10.8, high=12.0, low=10.7, close=11.5, volume=200
        ),
    ]
    assert compute_premarket_high(bars) == 11.0


def test_compute_premarket_high_is_none_without_premarket_bars() -> None:
    bars = [
        make_intraday_bar(
            "2026-07-22T09:31:00", open=10.8, high=12.0, low=10.7, close=11.5, volume=200
        )
    ]
    assert compute_premarket_high(bars) is None


def test_compute_rvol_divides_todays_volume_by_trailing_average() -> None:
    history = [
        make_bar(f"2026-06-{i:02d}", open=10, high=10, low=10, close=10, volume=1000)
        for i in range(1, 21)
    ]
    today = make_bar("2026-07-22", open=10, high=10, low=10, close=10, volume=3000)

    assert compute_rvol([*history, today], lookback_days=20) == 3.0


def test_compute_rvol_is_none_with_insufficient_history() -> None:
    bars = [make_bar("2026-07-22", open=10, high=10, low=10, close=10, volume=1000)]
    assert compute_rvol(bars, lookback_days=20) is None


def test_compute_rvol_is_none_when_average_volume_is_zero() -> None:
    history = [
        make_bar(f"2026-06-{i:02d}", open=10, high=10, low=10, close=10, volume=0)
        for i in range(1, 3)
    ]
    today = make_bar("2026-07-22", open=10, high=10, low=10, close=10, volume=100)

    assert compute_rvol([*history, today], lookback_days=2) is None
