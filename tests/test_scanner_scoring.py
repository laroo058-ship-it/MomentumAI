from datetime import datetime

from app.core.schemas.scanner import PatternType, ScanCandidate
from app.scanner.scoring import ScoringEngine, to_scan_results


def test_scoring_engine_ranks_by_combined_score() -> None:
    engine = ScoringEngine()
    candidates = [
        ScanCandidate(symbol="LOW", gap_pct=2.0, rvol=1.0),
        ScanCandidate(symbol="HIGH", gap_pct=40.0, rvol=18.0),
    ]

    results = engine.apply(candidates)

    assert [c.symbol for c in results] == ["HIGH", "LOW"]
    assert results[0].score is not None
    assert results[0].score > results[1].score


def test_scoring_engine_treats_missing_metrics_as_zero() -> None:
    engine = ScoringEngine()
    result = engine.apply([ScanCandidate(symbol="AAPL")])[0]

    assert result.score == 0.0


def test_gap_component_saturates_at_reference() -> None:
    engine = ScoringEngine(gap_weight=20.0, gap_reference_pct=50.0)
    at_reference = engine.apply([ScanCandidate(symbol="AAPL", gap_pct=50.0)])[0]
    past_reference = engine.apply([ScanCandidate(symbol="AAPL", gap_pct=100.0)])[0]

    assert at_reference.score == 20.0
    assert past_reference.score == 20.0


def test_rvol_component_scales_linearly_below_reference() -> None:
    engine = ScoringEngine(rvol_weight=20.0, rvol_reference=20.0, gap_weight=0.0)
    result = engine.apply([ScanCandidate(symbol="AAPL", rvol=10.0)])[0]

    assert result.score == 10.0


def test_float_component_full_points_under_threshold() -> None:
    engine = ScoringEngine(float_weight=15.0, float_full_points_max=10_000_000)
    result = engine.apply([ScanCandidate(symbol="AAPL", shares_float=7_200_000)])[0]

    assert result.score == 15.0


def test_float_component_zero_above_threshold() -> None:
    engine = ScoringEngine(float_weight=15.0, float_zero_points_at=50_000_000)
    result = engine.apply([ScanCandidate(symbol="AAPL", shares_float=60_000_000)])[0]

    assert result.score == 0.0


def test_float_component_is_zero_when_unavailable() -> None:
    engine = ScoringEngine(float_weight=15.0)
    result = engine.apply([ScanCandidate(symbol="AAPL", shares_float=None)])[0]

    assert result.score == 0.0


def test_market_cap_component_full_points_under_threshold() -> None:
    engine = ScoringEngine(market_cap_weight=10.0, market_cap_full_points_max=50_000_000.0)
    result = engine.apply([ScanCandidate(symbol="AAPL", market_cap=30_000_000.0)])[0]

    assert result.score == 10.0


def test_news_component_awarded_only_with_catalyst() -> None:
    engine = ScoringEngine(news_weight=10.0)
    with_catalyst = engine.apply([ScanCandidate(symbol="AAPL", catalyst="FDA")])[0]
    without_catalyst = engine.apply([ScanCandidate(symbol="AAPL", catalyst=None)])[0]

    assert with_catalyst.score == 10.0
    assert without_catalyst.score == 0.0


def test_vwap_component_awarded_only_when_above() -> None:
    engine = ScoringEngine(vwap_weight=10.0)
    above = engine.apply([ScanCandidate(symbol="AAPL", price=5.5, vwap=5.0)])[0]
    below = engine.apply([ScanCandidate(symbol="AAPL", price=4.5, vwap=5.0)])[0]
    unavailable = engine.apply([ScanCandidate(symbol="AAPL", price=5.5, vwap=None)])[0]

    assert above.score == 10.0
    assert below.score == 0.0
    assert unavailable.score == 0.0


def test_pattern_component_caps_at_configured_weight() -> None:
    engine = ScoringEngine(pattern_points_per_match=5.0, pattern_weight_cap=15.0)
    candidate = ScanCandidate(
        symbol="AAPL",
        patterns=[
            PatternType.NEW_HIGH,
            PatternType.HIGHER_HIGHS_HIGHER_LOWS,
            PatternType.RANGE_BREAKOUT,
            PatternType.BULL_FLAG,
        ],
    )
    result = engine.apply([candidate])[0]

    assert result.score == 15.0


def test_scoring_engine_preserves_other_fields() -> None:
    engine = ScoringEngine()
    candidate = ScanCandidate(symbol="AAPL", gap_pct=5.0, matched_criteria=["has_recent_news"])

    result = engine.apply([candidate])[0]

    assert result.matched_criteria == ["has_recent_news"]
    assert result.gap_pct == 5.0


def test_to_scan_results_carries_report_fields() -> None:
    candidate = ScanCandidate(
        symbol="AAPL",
        price=5.11,
        gap_pct=38.0,
        rvol=17.0,
        shares_float=7_200_000,
        market_cap=25_000_000.0,
        catalyst="FDA",
        vwap=5.0,
        ema9=5.2,
        ema20=4.9,
        atr=0.3,
        score=0.75,
        matched_criteria=["has_recent_news"],
        patterns=[PatternType.NEW_HIGH],
    )

    result = to_scan_results([candidate], scanned_at=datetime(2026, 7, 23, 9, 30))[0]

    assert result.symbol == "AAPL"
    assert result.score == 0.75
    assert result.matched_criteria == ["has_recent_news"]
    assert result.patterns == [PatternType.NEW_HIGH]
    assert result.above_vwap is True
    assert result.scanned_at == datetime(2026, 7, 23, 9, 30)


def test_to_scan_results_above_vwap_is_none_when_unavailable() -> None:
    result = to_scan_results([ScanCandidate(symbol="AAPL", price=5.0, vwap=None)])[0]

    assert result.above_vwap is None


def test_to_scan_results_defaults_scanned_at_to_now() -> None:
    result = to_scan_results([ScanCandidate(symbol="AAPL", score=0.5)])[0]

    assert result.scanned_at is not None


def test_to_scan_results_defaults_missing_score_to_zero() -> None:
    result = to_scan_results([ScanCandidate(symbol="AAPL")])[0]

    assert result.score == 0.0
