from app.indicators.support_resistance import compute_support_resistance
from tests.conftest import make_bar


def test_computes_support_and_resistance_over_lookback_window() -> None:
    bars = [
        make_bar("2026-06-01", open=10, high=12.0, low=9.0, close=10.5, volume=1000),
        make_bar("2026-06-02", open=10.5, high=15.0, low=10.0, close=11.0, volume=1000),
        make_bar("2026-06-03", open=11.0, high=11.5, low=8.0, close=10.8, volume=1000),
    ]
    result = compute_support_resistance(bars, lookback=3)

    assert result is not None
    assert result.resistance == 15.0
    assert result.support == 8.0


def test_lookback_window_excludes_older_bars() -> None:
    bars = [
        make_bar("2026-06-01", open=10, high=100.0, low=1.0, close=10.5, volume=1000),  # excluded
        make_bar("2026-06-02", open=10.5, high=12.0, low=9.0, close=11.0, volume=1000),
        make_bar("2026-06-03", open=11.0, high=13.0, low=8.5, close=10.8, volume=1000),
    ]
    result = compute_support_resistance(bars, lookback=2)

    assert result is not None
    assert result.resistance == 13.0
    assert result.support == 8.5


def test_returns_none_without_any_bars() -> None:
    assert compute_support_resistance([], lookback=20) is None
