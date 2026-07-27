"""Rule functions the Confidence Engine evaluates -- one per signal, each returning
`None` when the rule doesn't fire or there isn't enough data to evaluate it (never
raising), so a missing field contributes nothing rather than breaking the score. Every
rule that awards points returns a `ConfidenceReason`; every rule that only cautions
returns a plain warning string. `build_reasons()`/`build_warnings()` are the only
functions `ConfidenceEngine` calls -- the private `_*_reason`/`_*_warning` functions
are the individually testable units underneath.
"""

from app.confidence.models import ConfidenceReason
from app.confidence.weights import ConfidenceWeights
from app.core.schemas.indicators import IndicatorSnapshot
from app.core.schemas.market_data import MarketSnapshot
from app.core.schemas.scanner import ScanResult
from app.core.schemas.strategy import StrategyMatch


def _current_price(market: MarketSnapshot, scan_result: ScanResult) -> float | None:
    """The scored symbol's price -- from the snapshot's own quote if present, else the
    scan result's last known price."""
    for quote in market.quotes:
        if quote.symbol == scan_result.symbol:
            return quote.price
    return scan_result.price


def _gap_reason(scan_result: ScanResult, weights: ConfidenceWeights) -> ConfidenceReason | None:
    if scan_result.gap_pct is None or abs(scan_result.gap_pct) <= weights.gap_threshold_pct:
        return None
    return ConfidenceReason(
        label=f"Gap > {weights.gap_threshold_pct:.0f}%", points=weights.gap_points
    )


def _rvol_reason(scan_result: ScanResult, weights: ConfidenceWeights) -> ConfidenceReason | None:
    if scan_result.rvol is None or scan_result.rvol <= weights.rvol_threshold:
        return None
    return ConfidenceReason(
        label=f"RVOL > {weights.rvol_threshold:.0f}", points=weights.rvol_points
    )


def _float_reason(scan_result: ScanResult, weights: ConfidenceWeights) -> ConfidenceReason | None:
    if scan_result.shares_float is None or scan_result.shares_float >= weights.float_max:
        return None
    return ConfidenceReason(
        label=f"Float < {weights.float_max / 1_000_000:.0f}M", points=weights.float_points
    )


def _vwap_reason(
    market: MarketSnapshot,
    indicators: IndicatorSnapshot,
    scan_result: ScanResult,
    weights: ConfidenceWeights,
) -> ConfidenceReason | None:
    vwap = indicators.vwap if indicators.vwap is not None else scan_result.vwap
    price = _current_price(market, scan_result)
    if vwap is None or price is None or price <= vwap:
        return None
    return ConfidenceReason(label="Above VWAP", points=weights.vwap_points)


def _strategy_match_reason(
    strategy: StrategyMatch, weights: ConfidenceWeights
) -> ConfidenceReason | None:
    if not strategy.matched:
        return None
    return ConfidenceReason(
        label=f"Matches {strategy.strategy_name}", points=weights.strategy_match_points
    )


def _strategy_win_rate_reason(
    strategy: StrategyMatch, weights: ConfidenceWeights
) -> ConfidenceReason | None:
    if strategy.win_rate is None or strategy.win_rate <= weights.strategy_win_rate_threshold:
        return None
    return ConfidenceReason(
        label=f"Win Rate > {weights.strategy_win_rate_threshold:.0f}%",
        points=weights.strategy_win_rate_points,
    )


def build_reasons(
    market: MarketSnapshot,
    indicators: IndicatorSnapshot,
    scan_result: ScanResult,
    strategy: StrategyMatch,
    weights: ConfidenceWeights,
) -> list[ConfidenceReason]:
    """Every positive `ConfidenceReason` that fires for this symbol, in a fixed order."""
    candidates = [
        _gap_reason(scan_result, weights),
        _rvol_reason(scan_result, weights),
        _float_reason(scan_result, weights),
        _vwap_reason(market, indicators, scan_result, weights),
        _strategy_match_reason(strategy, weights),
        _strategy_win_rate_reason(strategy, weights),
    ]
    return [reason for reason in candidates if reason is not None]


def _breadth_warning(market: MarketSnapshot, weights: ConfidenceWeights) -> str | None:
    """Flags a snapshot where fewer than `breadth_min_ratio` of quotes are advancing
    (price above their own `previous_close`). Quotes without a `previous_close` are
    excluded from the ratio -- no live quote source populates it yet (see
    `StockQuote.previous_close`), so this is a no-op until one does, rather than
    penalizing every snapshot on missing data.
    """
    advancing = 0
    comparable = 0
    for quote in market.quotes:
        if quote.previous_close is None:
            continue
        comparable += 1
        if quote.price > quote.previous_close:
            advancing += 1

    if comparable == 0:
        return None
    if (advancing / comparable) >= weights.breadth_min_ratio:
        return None
    return "Weak Market Breadth"


def _strategy_mismatch_warning(strategy: StrategyMatch) -> str | None:
    if strategy.matched:
        return None
    return f"No {strategy.strategy_name} Match"


def _low_win_rate_warning(strategy: StrategyMatch, weights: ConfidenceWeights) -> str | None:
    if strategy.win_rate is None or strategy.win_rate >= weights.strategy_low_win_rate_threshold:
        return None
    return "Low Strategy Win Rate"


def build_warnings(
    market: MarketSnapshot, strategy: StrategyMatch, weights: ConfidenceWeights
) -> list[str]:
    """Every cautionary warning that fires for this symbol, in a fixed order."""
    candidates = [
        _breadth_warning(market, weights),
        _strategy_mismatch_warning(strategy),
        _low_win_rate_warning(strategy, weights),
    ]
    return [warning for warning in candidates if warning is not None]
