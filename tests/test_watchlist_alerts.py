from datetime import datetime

from app.core.schemas.market_data import StockQuote
from app.core.schemas.watchlist import ScoreReason, WatchlistEntry, WatchlistIndicators
from app.watchlist.alerts import (
    AlertEngine,
    BullishAlignmentRule,
    ScoreThresholdRule,
    TradableWindowRule,
)


def _entry(
    symbol: str = "AAPL",
    *,
    price: float = 10.0,
    ema9: float | None = None,
    ema20: float | None = None,
    score: float = 0.0,
    can_trade: bool | None = None,
    reasons: list[ScoreReason] | None = None,
) -> WatchlistEntry:
    return WatchlistEntry(
        symbol=symbol,
        quote=StockQuote(
            symbol=symbol, price=price, volume=1000, timestamp=datetime(2026, 7, 23, 10, 0)
        ),
        indicators=WatchlistIndicators(ema9=ema9, ema20=ema20),
        score=score,
        can_trade=can_trade,
        reasons=reasons or [],
        timestamp=datetime(2026, 7, 23, 10, 0),
    )


def test_score_threshold_rule_fires_at_or_above_threshold() -> None:
    rule = ScoreThresholdRule(threshold=70.0)
    assert rule.evaluate(_entry(score=70.0)) is True
    assert rule.evaluate(_entry(score=69.9)) is False


def test_bullish_alignment_rule_requires_price_above_both_emas_in_order() -> None:
    rule = BullishAlignmentRule()
    assert rule.evaluate(_entry(price=12.0, ema9=11.0, ema20=10.0)) is True
    assert rule.evaluate(_entry(price=12.0, ema9=9.0, ema20=10.0)) is False  # ema9 < ema20
    assert rule.evaluate(_entry(price=12.0, ema9=None, ema20=10.0)) is False


def test_tradable_window_rule_fires_only_when_can_trade_true() -> None:
    rule = TradableWindowRule()
    assert rule.evaluate(_entry(can_trade=True)) is True
    assert rule.evaluate(_entry(can_trade=False)) is False
    assert rule.evaluate(_entry(can_trade=None)) is False


def test_alert_engine_evaluates_every_rule_against_every_entry() -> None:
    engine = AlertEngine(rules=[ScoreThresholdRule(threshold=50.0)])
    entries = [_entry("AAPL", score=80.0), _entry("TSLA", score=10.0)]

    alerts = engine.evaluate(entries, now=datetime(2026, 7, 23, 10, 5))

    assert len(alerts) == 1
    assert alerts[0].symbol == "AAPL"
    assert alerts[0].rule_name == "score_threshold"
    assert alerts[0].triggered_at == datetime(2026, 7, 23, 10, 5)


def test_alert_engine_returns_no_alerts_when_no_rules_fire() -> None:
    engine = AlertEngine(rules=[ScoreThresholdRule(threshold=99.0)])
    entries = [_entry("AAPL", score=10.0)]

    assert engine.evaluate(entries) == []


def test_alert_engine_can_fire_multiple_rules_for_one_entry() -> None:
    engine = AlertEngine(rules=[ScoreThresholdRule(threshold=50.0), TradableWindowRule()])
    entries = [_entry("AAPL", score=80.0, can_trade=True)]

    alerts = engine.evaluate(entries)

    assert {alert.rule_name for alert in alerts} == {"score_threshold", "tradable_window"}


def test_alert_carries_the_entrys_score_reasons() -> None:
    reasons = [ScoreReason(label="Above EMA9", points=35.0)]
    engine = AlertEngine(rules=[ScoreThresholdRule(threshold=50.0)])
    entries = [_entry("AAPL", score=80.0, reasons=reasons)]

    alerts = engine.evaluate(entries)

    assert alerts[0].reasons == reasons
