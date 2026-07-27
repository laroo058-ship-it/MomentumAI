from app.core.schemas.scanner import ScanCandidate
from app.scanner.indicators import IndicatorEngine
from tests.conftest import make_bar


def test_ema_matches_hand_computed_value_for_flat_series() -> None:
    bars = [
        make_bar(f"2026-06-{i:02d}", open=10, high=10, low=10, close=10.0, volume=1000)
        for i in range(1, 10)
    ]
    candidate = ScanCandidate(symbol="AAPL", bars=bars)
    engine = IndicatorEngine(ema_short=9, ema_long=20, atr_period=14)

    result = engine.apply([candidate])[0]

    assert result.ema9 == 10.0
    assert result.ema20 is None  # not enough bars for a 20-period EMA


def test_ema_reacts_to_a_price_jump() -> None:
    flat = [
        make_bar(f"2026-06-{i:02d}", open=10, high=10, low=10, close=10.0, volume=1000)
        for i in range(1, 10)
    ]
    jump = make_bar("2026-06-10", open=10, high=15, low=10, close=15.0, volume=1000)
    candidate = ScanCandidate(symbol="AAPL", bars=[*flat, jump])
    engine = IndicatorEngine(ema_short=9)

    result = engine.apply([candidate])[0]

    assert result.ema9 is not None
    assert 10.0 < result.ema9 < 15.0


def test_ema_returns_none_with_insufficient_history() -> None:
    candidate = ScanCandidate(
        symbol="AAPL",
        bars=[make_bar("2026-07-22", open=10, high=10, low=10, close=10, volume=1000)],
    )
    engine = IndicatorEngine(ema_short=9, ema_long=20)

    result = engine.apply([candidate])[0]

    assert result.ema9 is None
    assert result.ema20 is None


def test_atr_matches_hand_computed_value_for_constant_range() -> None:
    bars = [
        make_bar(f"2026-06-{i:02d}", open=10, high=11, low=9, close=10, volume=1000)
        for i in range(1, 17)
    ]
    candidate = ScanCandidate(symbol="AAPL", bars=bars)
    engine = IndicatorEngine(atr_period=14)

    result = engine.apply([candidate])[0]

    # every bar has high-low=2 and no gap vs. prior close, so true range is always 2
    assert result.atr == 2.0


def test_atr_returns_none_with_insufficient_history() -> None:
    bars = [
        make_bar(f"2026-06-{i:02d}", open=10, high=11, low=9, close=10, volume=1000)
        for i in range(1, 5)
    ]
    candidate = ScanCandidate(symbol="AAPL", bars=bars)
    engine = IndicatorEngine(atr_period=14)

    result = engine.apply([candidate])[0]

    assert result.atr is None


def test_atr_captures_gap_based_true_range() -> None:
    bars = [
        make_bar(f"2026-06-{i:02d}", open=10, high=10.5, low=9.5, close=10, volume=1000)
        for i in range(1, 15)
    ]
    gapped = make_bar("2026-06-15", open=15, high=15.5, low=14.5, close=15, volume=1000)
    candidate = ScanCandidate(symbol="AAPL", bars=[*bars, gapped])
    engine = IndicatorEngine(atr_period=14)

    result = engine.apply([candidate])[0]

    assert result.atr is not None
    assert result.atr > 1.0  # the 5-point gap dominates the true range for that bar
