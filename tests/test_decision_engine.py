from datetime import datetime

from app.confidence.models import ConfidenceReason
from app.config.settings import DecisionSettings, get_settings
from app.core.schemas.regime import RegimeType
from app.decision.engine import DecisionEngine
from tests.conftest import (
    make_confidence_result,
    make_indicator_snapshot,
    make_scan_result,
    make_strategy_match,
)

NOW = datetime(2026, 7, 23, 10, 0)


def test_bullish_setup_produces_entry_stop_and_targets() -> None:
    engine = DecisionEngine(settings=DecisionSettings())
    scan_result = make_scan_result(price=12.0)
    indicators = make_indicator_snapshot(ema9=11.0, ema20=10.0)
    strategy = make_strategy_match(matched=True)
    confidence = make_confidence_result(confidence=80.0)

    record = engine.decide(scan_result, indicators, strategy, confidence, now=NOW)

    assert record.market_regime is RegimeType.BULL
    assert record.entry == 12.0
    assert record.stop == 12.0 * (1 - 0.03)
    assert [t.label for t in record.targets] == ["1R", "2R", "3R"]
    risk_per_share = record.entry - record.stop
    assert record.targets[0].price == record.entry + 1.0 * risk_per_share
    assert record.targets[1].price == record.entry + 2.0 * risk_per_share
    assert "Bullish market regime" in record.reasons
    assert record.symbol == "AAPL"
    assert record.strategy == "MomentumWindowStrategy"
    assert record.confidence == 80.0
    assert record.timestamp == NOW


def test_bearish_regime_withholds_entry_and_warns() -> None:
    engine = DecisionEngine()
    scan_result = make_scan_result(price=8.0)
    indicators = make_indicator_snapshot(ema9=9.0, ema20=10.0)
    confidence = make_confidence_result(confidence=80.0)

    record = engine.decide(scan_result, indicators, make_strategy_match(), confidence, now=NOW)

    assert record.market_regime is RegimeType.BEAR
    assert record.entry is None
    assert record.stop is None
    assert record.targets == []
    assert "Bearish regime -- entry/stop/targets withheld (long-only)" in record.warnings


def test_missing_price_withholds_entry_and_warns() -> None:
    engine = DecisionEngine()
    scan_result = make_scan_result(price=None)
    confidence = make_confidence_result(confidence=80.0)

    record = engine.decide(
        scan_result, make_indicator_snapshot(), make_strategy_match(), confidence, now=NOW
    )

    assert record.entry is None
    assert "No price available -- entry/stop/targets withheld" in record.warnings


def test_low_confidence_withholds_entry_and_warns() -> None:
    engine = DecisionEngine(settings=DecisionSettings(min_confidence_for_entry=60.0))
    scan_result = make_scan_result(price=10.0)
    confidence = make_confidence_result(confidence=40.0)

    record = engine.decide(
        scan_result, make_indicator_snapshot(), make_strategy_match(), confidence, now=NOW
    )

    assert record.entry is None
    assert "Confidence below 60 -- entry/stop/targets withheld" in record.warnings


def test_sideways_regime_with_no_indicator_data() -> None:
    engine = DecisionEngine()
    scan_result = make_scan_result(price=10.0)
    confidence = make_confidence_result(confidence=80.0)

    record = engine.decide(
        scan_result, make_indicator_snapshot(), make_strategy_match(), confidence, now=NOW
    )

    assert record.market_regime is RegimeType.SIDEWAYS
    assert record.entry == 10.0  # sideways isn't blocked, only bearish is


def test_high_volatility_regime_still_computes_levels_but_warns() -> None:
    engine = DecisionEngine(settings=DecisionSettings(high_volatility_atr_ratio=0.05))
    scan_result = make_scan_result(price=10.0)
    indicators = make_indicator_snapshot(atr=1.0)  # atr/price = 0.1 >= 0.05
    confidence = make_confidence_result(confidence=80.0)

    record = engine.decide(scan_result, indicators, make_strategy_match(), confidence, now=NOW)

    assert record.market_regime is RegimeType.HIGH_VOLATILITY
    assert record.entry == 10.0
    assert "High volatility regime -- stop/targets may be unreliable" in record.warnings


def test_reasons_and_warnings_carry_forward_from_confidence_result() -> None:
    engine = DecisionEngine()
    scan_result = make_scan_result(price=10.0)
    confidence = make_confidence_result(
        confidence=80.0,
        reasons=[ConfidenceReason(label="Gap > 30%", points=15.0)],
        warnings=["Weak Market Breadth"],
    )

    record = engine.decide(
        scan_result, make_indicator_snapshot(), make_strategy_match(), confidence, now=NOW
    )

    assert "Gap > 30%" in record.reasons
    assert "Weak Market Breadth" in record.warnings


def test_custom_stop_pct_and_reward_multiples_are_config_driven() -> None:
    settings = DecisionSettings(stop_pct=0.10, reward_multiples=[1.5])
    engine = DecisionEngine(settings=settings)
    scan_result = make_scan_result(price=100.0)
    confidence = make_confidence_result(confidence=80.0)

    record = engine.decide(
        scan_result, make_indicator_snapshot(), make_strategy_match(), confidence, now=NOW
    )

    assert record.stop == 90.0
    assert len(record.targets) == 1
    assert record.targets[0].label == "1.5R"
    assert record.targets[0].price == 100.0 + 1.5 * 10.0


def test_defaults_to_settings_sourced_config_when_none_passed() -> None:
    engine = DecisionEngine()
    scan_result = make_scan_result(price=10.0)
    confidence = make_confidence_result(confidence=80.0)

    record = engine.decide(
        scan_result, make_indicator_snapshot(), make_strategy_match(), confidence, now=NOW
    )

    assert record.stop == 10.0 * (1 - get_settings().decision.stop_pct)


def test_now_defaults_to_current_time_when_not_passed() -> None:
    engine = DecisionEngine()
    scan_result = make_scan_result(price=10.0)
    confidence = make_confidence_result(confidence=80.0)

    record = engine.decide(
        scan_result, make_indicator_snapshot(), make_strategy_match(), confidence
    )

    assert record.timestamp is not None
