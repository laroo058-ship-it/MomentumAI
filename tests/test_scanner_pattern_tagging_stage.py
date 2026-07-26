from app.core.schemas.scanner import PatternType, ScanCandidate
from app.scanner.pattern_engine import PatternTaggingStage
from tests.conftest import make_bar


def test_detects_new_high() -> None:
    bars = [make_bar("2026-07-20", open=10, high=10, low=9, close=9.5, volume=1000)] + [
        make_bar("2026-07-21", open=9.5, high=10.5, low=9.4, close=10.2, volume=1000)
    ]
    candidate = ScanCandidate(symbol="AAPL", bars=bars)
    stage = PatternTaggingStage(high_lookback=2)

    result = stage.apply([candidate])[0]

    assert PatternType.NEW_HIGH in result.patterns


def test_detects_higher_highs_higher_lows() -> None:
    bars = [
        make_bar("2026-07-20", open=10, high=10, low=9, close=9.8, volume=1000),
        make_bar("2026-07-21", open=9.9, high=11, low=9.5, close=10.8, volume=1000),
        make_bar("2026-07-22", open=10.9, high=12, low=10, close=11.8, volume=1000),
    ]
    candidate = ScanCandidate(symbol="AAPL", bars=bars)
    stage = PatternTaggingStage()

    result = stage.apply([candidate])[0]

    assert PatternType.HIGHER_HIGHS_HIGHER_LOWS in result.patterns


def test_detects_range_breakout() -> None:
    history = [
        make_bar(f"2026-07-{i:02d}", open=10, high=10.2, low=9.8, close=10.0, volume=1000)
        for i in range(1, 6)
    ]
    breakout = make_bar("2026-07-06", open=10.2, high=11.5, low=10.1, close=11.3, volume=2000)
    candidate = ScanCandidate(symbol="AAPL", bars=[*history, breakout])
    stage = PatternTaggingStage(range_lookback=5)

    result = stage.apply([candidate])[0]

    assert PatternType.RANGE_BREAKOUT in result.patterns


def test_no_patterns_for_flat_series() -> None:
    bars = [
        make_bar("2026-07-20", open=10, high=10.1, low=9.9, close=10.0, volume=1000),
        make_bar("2026-07-21", open=10.0, high=10.1, low=9.9, close=10.0, volume=1000),
        make_bar("2026-07-22", open=10.0, high=10.1, low=9.9, close=10.0, volume=1000),
    ]
    candidate = ScanCandidate(symbol="AAPL", bars=bars)
    stage = PatternTaggingStage(high_lookback=3, range_lookback=2)

    result = stage.apply([candidate])[0]

    assert result.patterns == [PatternType.NEW_HIGH]


def test_detects_bull_flag() -> None:
    pole = [
        make_bar("2026-07-01", open=10, high=10.1, low=9.9, close=10.0, volume=1000),
        make_bar("2026-07-02", open=10.0, high=10.6, low=9.9, close=10.5, volume=1000),
        make_bar("2026-07-03", open=10.5, high=11.1, low=10.4, close=11.0, volume=1000),
        make_bar("2026-07-04", open=11.0, high=12.1, low=10.9, close=12.0, volume=1000),
        make_bar("2026-07-05", open=12.0, high=13.1, low=11.9, close=13.0, volume=1000),
    ]
    flag = [
        make_bar("2026-07-06", open=13.0, high=13.2, low=12.9, close=13.1, volume=800),
        make_bar("2026-07-07", open=13.1, high=13.2, low=12.9, close=13.0, volume=700),
        make_bar("2026-07-08", open=13.0, high=13.2, low=12.9, close=13.0, volume=600),
    ]
    candidate = ScanCandidate(symbol="AAPL", bars=[*pole, *flag])
    stage = PatternTaggingStage()

    result = stage.apply([candidate])[0]

    assert PatternType.BULL_FLAG in result.patterns


def test_no_bull_flag_when_pole_gain_too_small() -> None:
    pole = [
        make_bar("2026-07-01", open=10, high=10.1, low=9.9, close=10.0, volume=1000),
        make_bar("2026-07-02", open=10.0, high=10.2, low=9.9, close=10.1, volume=1000),
        make_bar("2026-07-03", open=10.1, high=10.3, low=10.0, close=10.2, volume=1000),
        make_bar("2026-07-04", open=10.2, high=10.4, low=10.1, close=10.3, volume=1000),
        make_bar("2026-07-05", open=10.3, high=10.5, low=10.2, close=10.4, volume=1000),
    ]
    flag = [
        make_bar("2026-07-06", open=10.4, high=10.5, low=10.3, close=10.4, volume=800),
        make_bar("2026-07-07", open=10.4, high=10.5, low=10.3, close=10.4, volume=700),
        make_bar("2026-07-08", open=10.4, high=10.5, low=10.3, close=10.4, volume=600),
    ]
    candidate = ScanCandidate(symbol="AAPL", bars=[*pole, *flag])
    stage = PatternTaggingStage()

    result = stage.apply([candidate])[0]

    assert PatternType.BULL_FLAG not in result.patterns


def test_no_bull_flag_when_flag_range_too_wide() -> None:
    pole = [
        make_bar("2026-07-01", open=10, high=10.1, low=9.9, close=10.0, volume=1000),
        make_bar("2026-07-02", open=10.0, high=10.6, low=9.9, close=10.5, volume=1000),
        make_bar("2026-07-03", open=10.5, high=11.1, low=10.4, close=11.0, volume=1000),
        make_bar("2026-07-04", open=11.0, high=12.1, low=10.9, close=12.0, volume=1000),
        make_bar("2026-07-05", open=12.0, high=13.1, low=11.9, close=13.0, volume=1000),
    ]
    flag = [
        make_bar("2026-07-06", open=13.0, high=13.5, low=11.5, close=12.0, volume=800),
        make_bar("2026-07-07", open=12.0, high=13.5, low=11.0, close=12.5, volume=700),
        make_bar("2026-07-08", open=12.5, high=13.5, low=11.0, close=12.0, volume=600),
    ]
    candidate = ScanCandidate(symbol="AAPL", bars=[*pole, *flag])
    stage = PatternTaggingStage()

    result = stage.apply([candidate])[0]

    assert PatternType.BULL_FLAG not in result.patterns


def test_handles_insufficient_history() -> None:
    candidate = ScanCandidate(
        symbol="AAPL",
        bars=[make_bar("2026-07-22", open=10, high=10, low=10, close=10, volume=1000)],
    )
    stage = PatternTaggingStage()

    result = stage.apply([candidate])[0]

    assert result.patterns == []
