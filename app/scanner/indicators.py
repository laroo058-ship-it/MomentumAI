from app.core.pipeline import Stage
from app.core.schemas.market_data import PriceBar
from app.core.schemas.scanner import ScanCandidate


class IndicatorEngine(Stage[ScanCandidate, ScanCandidate]):
    """Attaches EMA9, EMA20, and ATR(14) computed from `candidate.bars`.

    Standard technical indicators: EMA smooths closing price with more weight on
    recent bars; ATR averages true range (a volatility measure) over the window.
    Candidates with too little history to compute a given indicator get `None` for it.
    """

    name = "indicator_engine"

    def __init__(self, *, ema_short: int = 9, ema_long: int = 20, atr_period: int = 14) -> None:
        self._ema_short = ema_short
        self._ema_long = ema_long
        self._atr_period = atr_period

    def apply(self, candidates: list[ScanCandidate]) -> list[ScanCandidate]:
        """Attach EMA9/EMA20/ATR to each candidate, computed from `candidate.bars`."""
        return [
            candidate.model_copy(
                update={
                    "ema9": self._ema(candidate.bars, self._ema_short),
                    "ema20": self._ema(candidate.bars, self._ema_long),
                    "atr": self._atr(candidate.bars, self._atr_period),
                }
            )
            for candidate in candidates
        ]

    @staticmethod
    def _ema(bars: list[PriceBar], period: int) -> float | None:
        if len(bars) < period:
            return None
        closes = [bar.close for bar in bars]
        multiplier = 2 / (period + 1)
        ema = sum(closes[:period]) / period
        for close in closes[period:]:
            ema = (close - ema) * multiplier + ema
        return ema

    @staticmethod
    def _atr(bars: list[PriceBar], period: int) -> float | None:
        if len(bars) < period + 1:
            return None
        window = bars[-(period + 1) :]
        true_ranges = [
            max(
                current.high - current.low,
                abs(current.high - previous.close),
                abs(current.low - previous.close),
            )
            for previous, current in zip(window, window[1:], strict=False)
        ]
        return sum(true_ranges) / len(true_ranges)
