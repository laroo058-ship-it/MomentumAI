from datetime import datetime

from app.confidence.engine import ConfidenceEngine
from app.confidence.models import ConfidenceGrade
from app.confidence.weights import ConfidenceWeights
from app.core.schemas.indicators import IndicatorSnapshot
from app.core.schemas.market_data import MarketSnapshot, StockQuote
from app.core.schemas.session import MarketSession
from app.core.schemas.strategy import StrategyMatch
from tests.conftest import make_scan_result

NOW = datetime(2026, 7, 23, 10, 0)


def _market(quotes: list[StockQuote] | None = None) -> MarketSnapshot:
    return MarketSnapshot(timestamp=NOW, session=MarketSession.MOMENTUM_WINDOW, quotes=quotes or [])


def _indicators(*, vwap: float | None = None) -> IndicatorSnapshot:
    return IndicatorSnapshot(symbol="AAPL", vwap=vwap, timestamp=NOW)


def _strategy(*, matched: bool = False, win_rate: float | None = None) -> StrategyMatch:
    return StrategyMatch(
        symbol="AAPL",
        strategy_name="MomentumWindowStrategy",
        matched=matched,
        win_rate=win_rate,
        timestamp=NOW,
    )


def test_score_matches_the_spec_worked_example() -> None:
    # Gap > 30%, RVOL > 8, Float < 10M, Above VWAP -- the four example reasons -- plus
    # a Weak Market Breadth warning from the snapshot.
    weights = ConfidenceWeights()
    engine = ConfidenceEngine(weights=weights)
    scan_result = make_scan_result(
        symbol="LTRY", gap_pct=35.0, rvol=9.0, shares_float=7_000_000, price=11.0
    )
    quotes = [StockQuote(symbol="A", price=9.0, previous_close=10.0, volume=1, timestamp=NOW)]

    result = engine.score(
        _market(quotes), _indicators(vwap=10.0), scan_result, _strategy(matched=False), now=NOW
    )

    labels = {reason.label for reason in result.reasons}
    assert labels == {"Gap > 30%", "RVOL > 8", "Float < 10M", "Above VWAP"}
    assert result.warnings == ["Weak Market Breadth", "No MomentumWindowStrategy Match"]
    expected_score = (
        weights.gap_points + weights.rvol_points + weights.float_points + weights.vwap_points
    )
    assert result.score == expected_score
    assert result.confidence == expected_score
    assert result.symbol == "LTRY"
    assert result.timestamp == NOW


def test_score_is_zero_with_no_data() -> None:
    engine = ConfidenceEngine()
    scan_result = make_scan_result()

    result = engine.score(_market(), _indicators(), scan_result, _strategy(), now=NOW)

    assert result.score == 0.0
    assert result.confidence == 0.0
    assert result.reasons == []


def test_confidence_is_clamped_to_100_even_if_reasons_sum_higher() -> None:
    weights = ConfidenceWeights(
        gap_points=40.0, rvol_points=40.0, float_points=40.0, vwap_points=40.0
    )
    engine = ConfidenceEngine(weights=weights)
    scan_result = make_scan_result(gap_pct=35.0, rvol=9.0, shares_float=1_000_000, price=11.0)

    result = engine.score(
        _market(), _indicators(vwap=10.0), scan_result, _strategy(matched=False), now=NOW
    )

    assert result.score == 160.0
    assert result.confidence == 100.0


def test_grade_buckets_follow_configured_cutoffs() -> None:
    weights = ConfidenceWeights(
        gap_points=95.0,
        gap_threshold_pct=0.0,
        grade_a_min=90.0,
        grade_b_min=75.0,
        grade_c_min=60.0,
        grade_d_min=40.0,
    )
    engine = ConfidenceEngine(weights=weights)
    scan_result = make_scan_result(gap_pct=1.0)

    result = engine.score(_market(), _indicators(), scan_result, _strategy(), now=NOW)

    assert result.confidence == 95.0
    assert result.grade == ConfidenceGrade.A


def test_grade_is_f_with_no_reasons() -> None:
    engine = ConfidenceEngine()
    scan_result = make_scan_result()

    result = engine.score(_market(), _indicators(), scan_result, _strategy(), now=NOW)

    assert result.grade == ConfidenceGrade.F


def test_strategy_mismatch_and_low_win_rate_both_warn() -> None:
    engine = ConfidenceEngine()
    scan_result = make_scan_result()
    strategy = _strategy(matched=False, win_rate=20.0)

    result = engine.score(_market(), _indicators(), scan_result, strategy, now=NOW)

    assert "No MomentumWindowStrategy Match" in result.warnings
    assert "Low Strategy Win Rate" in result.warnings


def test_strategy_match_and_win_rate_award_reasons() -> None:
    engine = ConfidenceEngine()
    scan_result = make_scan_result()
    strategy = _strategy(matched=True, win_rate=75.0)

    result = engine.score(_market(), _indicators(), scan_result, strategy, now=NOW)

    labels = {reason.label for reason in result.reasons}
    assert labels == {"Matches MomentumWindowStrategy", "Win Rate > 60%"}
    assert result.warnings == []


def test_defaults_to_settings_sourced_weights_when_none_passed() -> None:
    engine = ConfidenceEngine()
    scan_result = make_scan_result(gap_pct=35.0)

    result = engine.score(_market(), _indicators(), scan_result, _strategy(), now=NOW)

    assert result.score == ConfidenceWeights.from_settings().gap_points


def test_now_defaults_to_current_time_when_not_passed() -> None:
    engine = ConfidenceEngine()
    scan_result = make_scan_result()

    result = engine.score(_market(), _indicators(), scan_result, _strategy())

    assert result.timestamp is not None
