from datetime import UTC, datetime

from app.core.indicator_math import compute_rvol, compute_vwap
from app.core.logger import logger
from app.core.schemas.indicators import IndicatorSnapshot
from app.core.schemas.scanner import ScanCandidate
from app.indicators.opening_range import compute_opening_range
from app.indicators.support_resistance import compute_support_resistance
from app.providers.interfaces.market_data import MarketDataProvider
from app.scanner.indicators import IndicatorEngine as ScannerIndicatorEngine


class IndicatorEngine:
    """Computes a full `IndicatorSnapshot` for a symbol: EMA9/EMA20/ATR, VWAP, RVOL,
    Opening Range, and Support/Resistance.

    Reuses the scanner's own `IndicatorEngine` for EMA/ATR (imported here as
    `ScannerIndicatorEngine` -- two different classes share the name `IndicatorEngine`
    in two different packages, deliberately) and `app.core.indicator_math` for
    VWAP/RVOL, rather than reimplementing any of that logic. Opening Range and
    Support/Resistance are the two genuinely new detectors
    (`app/indicators/opening_range.py`, `app/indicators/support_resistance.py`).

    The market data provider stays abstract (`MarketDataProvider`, injected) -- no
    broker/live-order integration required.
    """

    def __init__(
        self,
        market_data: MarketDataProvider,
        *,
        ema_short: int = 9,
        ema_long: int = 20,
        atr_period: int = 14,
        rvol_lookback_days: int = 20,
        opening_range_minutes: int = 5,
        support_resistance_lookback: int = 20,
        bar_period: str = "3mo",
        bar_interval: str = "1d",
    ) -> None:
        self._market_data = market_data
        self._scanner_indicator_engine = ScannerIndicatorEngine(
            ema_short=ema_short, ema_long=ema_long, atr_period=atr_period
        )
        self._rvol_lookback_days = rvol_lookback_days
        self._opening_range_minutes = opening_range_minutes
        self._support_resistance_lookback = support_resistance_lookback
        self._bar_period = bar_period
        self._bar_interval = bar_interval

    def snapshot(self, symbol: str, *, now: datetime | None = None) -> IndicatorSnapshot:
        """Fetch fresh bars for `symbol` and compute every indicator into one snapshot."""
        moment = now or datetime.now(UTC)
        bars = self._market_data.get_price_history(
            symbol, period=self._bar_period, interval=self._bar_interval
        )
        intraday_bars = self._market_data.get_intraday_bars(symbol)

        [scored] = self._scanner_indicator_engine.apply([ScanCandidate(symbol=symbol, bars=bars)])

        snapshot = IndicatorSnapshot(
            symbol=symbol,
            ema9=scored.ema9,
            ema20=scored.ema20,
            atr=scored.atr,
            vwap=compute_vwap(intraday_bars),
            rvol=compute_rvol(bars, lookback_days=self._rvol_lookback_days),
            opening_range=compute_opening_range(intraday_bars, minutes=self._opening_range_minutes),
            support_resistance=compute_support_resistance(
                bars, lookback=self._support_resistance_lookback
            ),
            timestamp=moment,
        )
        logger.debug("Computed indicator snapshot for {}", symbol)
        return snapshot
