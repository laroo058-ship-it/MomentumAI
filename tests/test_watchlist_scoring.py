from datetime import datetime

from app.core.schemas.market_data import StockQuote
from app.core.schemas.watchlist import WatchlistIndicators
from app.watchlist.scoring import WatchlistScorer


def _quote(price: float) -> StockQuote:
    return StockQuote(
        symbol="AAPL", price=price, volume=1000, timestamp=datetime(2026, 7, 23, 10, 0)
    )


def test_no_points_or_reasons_without_indicators() -> None:
    scorer = WatchlistScorer()
    score, reasons = scorer.score(_quote(10.0), WatchlistIndicators())

    assert score == 0.0
    assert reasons == []


def test_awards_points_for_price_above_ema9() -> None:
    scorer = WatchlistScorer(above_ema9_points=35.0)
    score, reasons = scorer.score(_quote(11.0), WatchlistIndicators(ema9=10.0))

    assert score == 35.0
    assert reasons[0].label == "Above EMA9"
    assert reasons[0].points == 35.0


def test_no_points_when_price_below_ema9() -> None:
    scorer = WatchlistScorer(above_ema9_points=35.0)
    score, reasons = scorer.score(_quote(9.0), WatchlistIndicators(ema9=10.0))

    assert score == 0.0
    assert reasons == []


def test_awards_points_for_bullish_ema_alignment() -> None:
    scorer = WatchlistScorer(
        above_ema9_points=35.0, above_ema20_points=35.0, bullish_alignment_points=30.0
    )
    score, reasons = scorer.score(_quote(12.0), WatchlistIndicators(ema9=11.0, ema20=10.0))

    assert score == 100.0
    labels = {reason.label for reason in reasons}
    assert labels == {"Above EMA9", "Above EMA20", "EMA9 above EMA20 (bullish alignment)"}


def test_no_bullish_alignment_when_ema9_below_ema20() -> None:
    scorer = WatchlistScorer(
        above_ema9_points=35.0, above_ema20_points=35.0, bullish_alignment_points=30.0
    )
    # price above ema9 but below ema20, and ema9 < ema20 -- only "Above EMA9" fires
    score, reasons = scorer.score(_quote(12.0), WatchlistIndicators(ema9=9.0, ema20=13.0))

    labels = {reason.label for reason in reasons}
    assert labels == {"Above EMA9"}
    assert score == 35.0
