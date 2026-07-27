from datetime import datetime

from app.confidence.models import ConfidenceReason
from app.core.schemas.regime import RegimeType
from app.patterns.models import PatternMatch
from app.research.feature_attribution import Feature, build_feature_attribution
from tests.conftest import (
    make_confidence_result,
    make_decision_record,
    make_indicator_snapshot,
    make_scan_result,
)

NOW = datetime(2026, 7, 23, 10, 0)


def test_gap_contribution_comes_from_the_matching_confidence_reason() -> None:
    scan_result = make_scan_result(gap_pct=35.0)
    confidence = make_confidence_result(reasons=[ConfidenceReason(label="Gap > 30%", points=15.0)])
    decision = make_decision_record()

    attribution = build_feature_attribution(
        scan_result, make_indicator_snapshot(), confidence, decision
    )

    gap = next(c for c in attribution.contributions if c.feature is Feature.GAP)
    assert gap.contribution == 15.0
    assert gap.explanation == "Gap > 30%"


def test_gap_contribution_is_zero_when_no_reason_fired() -> None:
    scan_result = make_scan_result(gap_pct=5.0)
    confidence = make_confidence_result(reasons=[])
    decision = make_decision_record()

    attribution = build_feature_attribution(
        scan_result, make_indicator_snapshot(), confidence, decision
    )

    gap = next(c for c in attribution.contributions if c.feature is Feature.GAP)
    assert gap.contribution == 0.0
    assert "5.0%" in gap.explanation


def test_gap_contribution_explains_missing_data() -> None:
    scan_result = make_scan_result(gap_pct=None)
    attribution = build_feature_attribution(
        scan_result, make_indicator_snapshot(), make_confidence_result(), make_decision_record()
    )
    gap = next(c for c in attribution.contributions if c.feature is Feature.GAP)
    assert gap.contribution == 0.0
    assert "No gap data" in gap.explanation


def test_relative_volume_and_float_and_vwap_pull_from_matching_reasons() -> None:
    scan_result = make_scan_result(rvol=9.0, shares_float=5_000_000)
    confidence = make_confidence_result(
        reasons=[
            ConfidenceReason(label="RVOL > 8", points=15.0),
            ConfidenceReason(label="Float < 10M", points=15.0),
            ConfidenceReason(label="Above VWAP", points=10.0),
        ]
    )
    decision = make_decision_record()

    attribution = build_feature_attribution(
        scan_result, make_indicator_snapshot(), confidence, decision
    )
    by_feature = {c.feature: c for c in attribution.contributions}

    assert by_feature[Feature.RELATIVE_VOLUME].contribution == 15.0
    assert by_feature[Feature.FLOAT].contribution == 15.0
    assert by_feature[Feature.VWAP].contribution == 10.0


def test_ema_alignment_is_informational_not_scored() -> None:
    scan_result = make_scan_result()
    indicators = make_indicator_snapshot(ema9=11.0, ema20=10.0)
    attribution = build_feature_attribution(
        scan_result, indicators, make_confidence_result(), make_decision_record()
    )

    ema = next(c for c in attribution.contributions if c.feature is Feature.EMA_ALIGNMENT)
    assert ema.contribution == 0.0
    assert "bullish alignment" in ema.explanation


def test_ema_alignment_explains_missing_data() -> None:
    scan_result = make_scan_result()
    attribution = build_feature_attribution(
        scan_result, make_indicator_snapshot(), make_confidence_result(), make_decision_record()
    )
    ema = next(c for c in attribution.contributions if c.feature is Feature.EMA_ALIGNMENT)
    assert "unavailable" in ema.explanation


def test_market_regime_reflects_the_decision_record() -> None:
    decision = make_decision_record(
        market_regime=RegimeType.BULL, reasons=["Bullish market regime"]
    )
    attribution = build_feature_attribution(
        make_scan_result(), make_indicator_snapshot(), make_confidence_result(), decision
    )
    regime = next(c for c in attribution.contributions if c.feature is Feature.MARKET_REGIME)
    assert "bull" in regime.explanation


def test_news_contribution_reflects_the_catalyst() -> None:
    scan_result = make_scan_result(catalyst="FDA")
    attribution = build_feature_attribution(
        scan_result, make_indicator_snapshot(), make_confidence_result(), make_decision_record()
    )
    news = next(c for c in attribution.contributions if c.feature is Feature.NEWS)
    assert news.contribution == 0.0
    assert "FDA" in news.explanation


def test_news_contribution_when_no_catalyst() -> None:
    attribution = build_feature_attribution(
        make_scan_result(catalyst=None),
        make_indicator_snapshot(),
        make_confidence_result(),
        make_decision_record(),
    )
    news = next(c for c in attribution.contributions if c.feature is Feature.NEWS)
    assert "No catalyst" in news.explanation


def test_pattern_contribution_uses_the_pattern_matchs_own_confidence() -> None:
    pattern_match = PatternMatch(
        symbol="AAPL",
        pattern_name="bull_flag",
        confidence=85.0,
        reasons=["Pole gained 20%"],
        timestamp=NOW,
    )
    attribution = build_feature_attribution(
        make_scan_result(),
        make_indicator_snapshot(),
        make_confidence_result(),
        make_decision_record(),
        pattern_match=pattern_match,
    )
    pattern = next(c for c in attribution.contributions if c.feature is Feature.PATTERN)
    assert pattern.contribution == 85.0
    assert "bull_flag" in pattern.explanation
    assert "Pole gained 20%" in pattern.explanation


def test_pattern_contribution_when_nothing_matched() -> None:
    attribution = build_feature_attribution(
        make_scan_result(),
        make_indicator_snapshot(),
        make_confidence_result(),
        make_decision_record(),
    )
    pattern = next(c for c in attribution.contributions if c.feature is Feature.PATTERN)
    assert pattern.contribution == 0.0
    assert "No pattern matched" in pattern.explanation


def test_attribution_covers_all_eight_features_exactly_once() -> None:
    attribution = build_feature_attribution(
        make_scan_result(),
        make_indicator_snapshot(),
        make_confidence_result(),
        make_decision_record(),
    )
    features = [c.feature for c in attribution.contributions]
    assert len(features) == len(set(features)) == 8


def test_attribution_carries_symbol_and_timestamp() -> None:
    scan_result = make_scan_result(symbol="TSLA")
    decision = make_decision_record(symbol="TSLA", timestamp=NOW)
    attribution = build_feature_attribution(
        scan_result, make_indicator_snapshot(), make_confidence_result(), decision
    )
    assert attribution.symbol == "TSLA"
    assert attribution.timestamp == NOW
