from datetime import datetime

from app.confidence.reasons import (
    _breadth_warning,
    _current_price,
    _float_reason,
    _gap_reason,
    _low_win_rate_warning,
    _rvol_reason,
    _strategy_match_reason,
    _strategy_mismatch_warning,
    _strategy_win_rate_reason,
    _vwap_reason,
    build_reasons,
    build_warnings,
)
from app.confidence.weights import ConfidenceWeights
from app.core.schemas.indicators import IndicatorSnapshot
from app.core.schemas.market_data import MarketSnapshot, StockQuote
from app.core.schemas.session import MarketSession
from app.core.schemas.strategy import StrategyMatch
from tests.conftest import make_scan_result

WEIGHTS = ConfidenceWeights()
NOW = datetime(2026, 7, 23, 10, 0)


def _snapshot(quotes: list[StockQuote] | None = None) -> MarketSnapshot:
    return MarketSnapshot(timestamp=NOW, session=MarketSession.MOMENTUM_WINDOW, quotes=quotes or [])


def _indicators(*, vwap: float | None = None) -> IndicatorSnapshot:
    return IndicatorSnapshot(symbol="AAPL", vwap=vwap, timestamp=NOW)


def _strategy(*, matched: bool = True, win_rate: float | None = None) -> StrategyMatch:
    return StrategyMatch(
        symbol="AAPL",
        strategy_name="MomentumWindowStrategy",
        matched=matched,
        win_rate=win_rate,
        timestamp=NOW,
    )


# -- Gap --------------------------------------------------------------------


def test_gap_reason_fires_above_threshold() -> None:
    reason = _gap_reason(make_scan_result(gap_pct=31.0), WEIGHTS)
    assert reason is not None
    assert reason.label == "Gap > 30%"
    assert reason.points == WEIGHTS.gap_points


def test_gap_reason_uses_absolute_value_for_gap_downs() -> None:
    reason = _gap_reason(make_scan_result(gap_pct=-31.0), WEIGHTS)
    assert reason is not None


def test_gap_reason_silent_at_or_below_threshold() -> None:
    assert _gap_reason(make_scan_result(gap_pct=30.0), WEIGHTS) is None


def test_gap_reason_silent_when_missing() -> None:
    assert _gap_reason(make_scan_result(gap_pct=None), WEIGHTS) is None


# -- RVOL ---------------------------------------------------------------


def test_rvol_reason_fires_above_threshold() -> None:
    reason = _rvol_reason(make_scan_result(rvol=8.5), WEIGHTS)
    assert reason is not None
    assert reason.label == "RVOL > 8"


def test_rvol_reason_silent_at_or_below_threshold() -> None:
    assert _rvol_reason(make_scan_result(rvol=8.0), WEIGHTS) is None


# -- Float ----------------------------------------------------------------


def test_float_reason_fires_below_max() -> None:
    reason = _float_reason(make_scan_result(shares_float=5_000_000), WEIGHTS)
    assert reason is not None
    assert reason.label == "Float < 10M"


def test_float_reason_silent_at_or_above_max() -> None:
    assert _float_reason(make_scan_result(shares_float=10_000_000), WEIGHTS) is None


# -- VWAP -------------------------------------------------------------------


def test_vwap_reason_fires_when_price_above_indicator_vwap() -> None:
    scan_result = make_scan_result(price=11.0)
    reason = _vwap_reason(_snapshot(), _indicators(vwap=10.0), scan_result, WEIGHTS)
    assert reason is not None
    assert reason.label == "Above VWAP"


def test_vwap_reason_falls_back_to_scan_result_vwap() -> None:
    scan_result = make_scan_result(price=11.0, vwap=10.0)
    reason = _vwap_reason(_snapshot(), _indicators(vwap=None), scan_result, WEIGHTS)
    assert reason is not None


def test_vwap_reason_silent_when_at_or_below_vwap() -> None:
    scan_result = make_scan_result(price=9.0)
    assert _vwap_reason(_snapshot(), _indicators(vwap=10.0), scan_result, WEIGHTS) is None


def test_vwap_reason_prefers_snapshot_quote_price_over_scan_result_price() -> None:
    quote = StockQuote(symbol="AAPL", price=11.0, volume=1000, timestamp=NOW)
    scan_result = make_scan_result(price=5.0)  # stale -- snapshot quote should win
    reason = _vwap_reason(_snapshot([quote]), _indicators(vwap=10.0), scan_result, WEIGHTS)
    assert reason is not None


def test_current_price_falls_back_to_scan_result_when_symbol_not_in_snapshot() -> None:
    scan_result = make_scan_result(symbol="AAPL", price=7.0)
    assert _current_price(_snapshot(), scan_result) == 7.0


# -- Strategy match / win rate ------------------------------------------


def test_strategy_match_reason_fires_when_matched() -> None:
    reason = _strategy_match_reason(_strategy(matched=True), WEIGHTS)
    assert reason is not None
    assert reason.label == "Matches MomentumWindowStrategy"


def test_strategy_match_reason_silent_when_not_matched() -> None:
    assert _strategy_match_reason(_strategy(matched=False), WEIGHTS) is None


def test_strategy_win_rate_reason_fires_above_threshold() -> None:
    reason = _strategy_win_rate_reason(_strategy(win_rate=65.0), WEIGHTS)
    assert reason is not None
    assert reason.label == "Win Rate > 60%"


def test_strategy_win_rate_reason_silent_when_none() -> None:
    assert _strategy_win_rate_reason(_strategy(win_rate=None), WEIGHTS) is None


def test_strategy_win_rate_reason_silent_at_or_below_threshold() -> None:
    assert _strategy_win_rate_reason(_strategy(win_rate=60.0), WEIGHTS) is None


# -- Warnings -----------------------------------------------------------


def test_breadth_warning_fires_when_few_quotes_advancing() -> None:
    quotes = [
        StockQuote(symbol="A", price=9.0, previous_close=10.0, volume=1, timestamp=NOW),
        StockQuote(symbol="B", price=9.0, previous_close=10.0, volume=1, timestamp=NOW),
        StockQuote(symbol="C", price=11.0, previous_close=10.0, volume=1, timestamp=NOW),
    ]
    assert _breadth_warning(_snapshot(quotes), WEIGHTS) == "Weak Market Breadth"


def test_breadth_warning_silent_when_majority_advancing() -> None:
    quotes = [
        StockQuote(symbol="A", price=11.0, previous_close=10.0, volume=1, timestamp=NOW),
        StockQuote(symbol="B", price=11.0, previous_close=10.0, volume=1, timestamp=NOW),
        StockQuote(symbol="C", price=9.0, previous_close=10.0, volume=1, timestamp=NOW),
    ]
    assert _breadth_warning(_snapshot(quotes), WEIGHTS) is None


def test_breadth_warning_silent_without_previous_close_data() -> None:
    quotes = [StockQuote(symbol="A", price=9.0, volume=1, timestamp=NOW)]
    assert _breadth_warning(_snapshot(quotes), WEIGHTS) is None


def test_breadth_warning_silent_on_empty_snapshot() -> None:
    assert _breadth_warning(_snapshot(), WEIGHTS) is None


def test_strategy_mismatch_warning_fires_when_not_matched() -> None:
    assert _strategy_mismatch_warning(_strategy(matched=False)) == "No MomentumWindowStrategy Match"


def test_strategy_mismatch_warning_silent_when_matched() -> None:
    assert _strategy_mismatch_warning(_strategy(matched=True)) is None


def test_low_win_rate_warning_fires_below_threshold() -> None:
    assert _low_win_rate_warning(_strategy(win_rate=30.0), WEIGHTS) == "Low Strategy Win Rate"


def test_low_win_rate_warning_silent_when_none() -> None:
    assert _low_win_rate_warning(_strategy(win_rate=None), WEIGHTS) is None


# -- Aggregation ----------------------------------------------------------


def test_build_reasons_matches_the_spec_worked_example() -> None:
    scan_result = make_scan_result(gap_pct=35.0, rvol=9.0, shares_float=7_000_000, price=11.0)
    reasons = build_reasons(
        _snapshot(), _indicators(vwap=10.0), scan_result, _strategy(matched=False), WEIGHTS
    )
    labels = {reason.label for reason in reasons}
    assert labels == {"Gap > 30%", "RVOL > 8", "Float < 10M", "Above VWAP"}


def test_build_reasons_empty_when_nothing_fires() -> None:
    scan_result = make_scan_result()
    reasons = build_reasons(
        _snapshot(), _indicators(), scan_result, _strategy(matched=False), WEIGHTS
    )
    assert reasons == []


def test_build_warnings_includes_weak_breadth() -> None:
    quotes = [StockQuote(symbol="A", price=9.0, previous_close=10.0, volume=1, timestamp=NOW)]
    warnings = build_warnings(_snapshot(quotes), _strategy(matched=True), WEIGHTS)
    assert warnings == ["Weak Market Breadth"]
