from datetime import datetime

from app.core.schemas.regime import RegimeType
from app.patterns.models import PatternMatch
from app.research.feature_vector import build_feature_vector
from tests.conftest import (
    make_confidence_result,
    make_decision_record,
    make_indicator_snapshot,
    make_scan_result,
)

NOW = datetime(2026, 7, 23, 10, 0)


def test_build_feature_vector_carries_scan_result_fields() -> None:
    scan_result = make_scan_result(
        symbol="AAPL", gap_pct=35.0, rvol=9.0, shares_float=7_000_000, price=11.0
    )
    decision = make_decision_record(symbol="AAPL", market_regime=RegimeType.BULL, timestamp=NOW)
    confidence = make_confidence_result(score=95.0, confidence=80.0)

    vector = build_feature_vector(scan_result, make_indicator_snapshot(), decision, confidence)

    assert vector.symbol == "AAPL"
    assert vector.gap_percent == 35.0
    assert vector.relative_volume == 9.0
    assert vector.shares_float == 7_000_000
    assert vector.price == 11.0
    assert vector.market_regime is RegimeType.BULL
    assert vector.confidence == 80.0
    assert vector.score == 95.0
    assert vector.timestamp == NOW


def test_vwap_distance_uses_indicator_vwap_when_present() -> None:
    scan_result = make_scan_result(price=11.0, vwap=10.0)
    indicators = make_indicator_snapshot(vwap=10.0)
    vector = build_feature_vector(
        scan_result, indicators, make_decision_record(), make_confidence_result()
    )
    assert vector.vwap_distance_pct == 10.0


def test_vwap_distance_falls_back_to_scan_result_vwap() -> None:
    scan_result = make_scan_result(price=11.0, vwap=10.0)
    vector = build_feature_vector(
        scan_result,
        make_indicator_snapshot(vwap=None),
        make_decision_record(),
        make_confidence_result(),
    )
    assert vector.vwap_distance_pct == 10.0


def test_vwap_distance_is_none_without_vwap_data() -> None:
    scan_result = make_scan_result(price=11.0, vwap=None)
    vector = build_feature_vector(
        scan_result,
        make_indicator_snapshot(vwap=None),
        make_decision_record(),
        make_confidence_result(),
    )
    assert vector.vwap_distance_pct is None


def test_ema_alignment_true_when_ema9_above_ema20() -> None:
    indicators = make_indicator_snapshot(ema9=11.0, ema20=10.0)
    vector = build_feature_vector(
        make_scan_result(), indicators, make_decision_record(), make_confidence_result()
    )
    assert vector.ema_alignment is True


def test_ema_alignment_false_when_ema9_at_or_below_ema20() -> None:
    indicators = make_indicator_snapshot(ema9=9.0, ema20=10.0)
    vector = build_feature_vector(
        make_scan_result(), indicators, make_decision_record(), make_confidence_result()
    )
    assert vector.ema_alignment is False


def test_ema_alignment_none_without_ema_data() -> None:
    vector = build_feature_vector(
        make_scan_result(),
        make_indicator_snapshot(),
        make_decision_record(),
        make_confidence_result(),
    )
    assert vector.ema_alignment is None


def test_pattern_field_reflects_the_pattern_match_name() -> None:
    pattern_match = PatternMatch(
        symbol="AAPL", pattern_name="bull_flag", confidence=85.0, timestamp=NOW
    )
    vector = build_feature_vector(
        make_scan_result(),
        make_indicator_snapshot(),
        make_decision_record(),
        make_confidence_result(),
        pattern_match=pattern_match,
    )
    assert vector.pattern == "bull_flag"


def test_pattern_field_is_none_without_a_match() -> None:
    vector = build_feature_vector(
        make_scan_result(),
        make_indicator_snapshot(),
        make_decision_record(),
        make_confidence_result(),
    )
    assert vector.pattern is None
