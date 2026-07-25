from app.core.pipeline import Stage
from app.core.schemas.market_data import PriceBar
from app.core.schemas.scanner import PatternType, ScanCandidate


class PatternEngine(Stage[ScanCandidate, ScanCandidate]):
    """Tags candidates with simple, deterministic chart-pattern heuristics.

    This is a v1 heuristic engine, not a tuned/backtested model -- in the same spirit as
    `MarketRegimeEngine`. Reads `candidate.bars` (already fetched by `MarketDataStage`);
    doesn't call any provider itself.
    """

    name = "pattern_engine"

    def __init__(
        self,
        *,
        high_lookback: int = 20,
        range_lookback: int = 10,
        pole_bars: int = 5,
        flag_bars: int = 3,
        min_pole_gain_pct: float = 15.0,
        max_flag_range_pct: float = 5.0,
    ) -> None:
        self._high_lookback = high_lookback
        self._range_lookback = range_lookback
        self._pole_bars = pole_bars
        self._flag_bars = flag_bars
        self._min_pole_gain_pct = min_pole_gain_pct
        self._max_flag_range_pct = max_flag_range_pct

    def apply(self, candidates: list[ScanCandidate]) -> list[ScanCandidate]:
        """Tag each candidate with whatever chart patterns `candidate.bars` matches."""
        return [
            candidate.model_copy(update={"patterns": self._detect(candidate.bars)})
            for candidate in candidates
        ]

    def _detect(self, bars: list[PriceBar]) -> list[PatternType]:
        patterns: list[PatternType] = []
        if len(bars) < 2:
            return patterns

        if self._is_new_high(bars):
            patterns.append(PatternType.NEW_HIGH)
        if self._is_higher_highs_higher_lows(bars):
            patterns.append(PatternType.HIGHER_HIGHS_HIGHER_LOWS)
        if self._is_range_breakout(bars):
            patterns.append(PatternType.RANGE_BREAKOUT)
        if self._is_bull_flag(bars):
            patterns.append(PatternType.BULL_FLAG)
        return patterns

    def _is_new_high(self, bars: list[PriceBar]) -> bool:
        window = bars[-self._high_lookback :]
        return window[-1].high >= max(bar.high for bar in window)

    def _is_higher_highs_higher_lows(self, bars: list[PriceBar]) -> bool:
        window = bars[-3:]
        if len(window) < 3:
            return False
        highs_rising = window[0].high < window[1].high < window[2].high
        lows_rising = window[0].low < window[1].low < window[2].low
        return highs_rising and lows_rising

    def _is_range_breakout(self, bars: list[PriceBar]) -> bool:
        window = bars[-(self._range_lookback + 1) :]
        if len(window) < 2:
            return False
        *history, today = window
        range_high = max(bar.high for bar in history)
        return today.close > range_high

    def _is_bull_flag(self, bars: list[PriceBar]) -> bool:
        needed = self._pole_bars + self._flag_bars
        if len(bars) < needed:
            return False

        window = bars[-needed:]
        pole, flag = window[: self._pole_bars], window[self._pole_bars :]

        pole_gain_pct = (pole[-1].close - pole[0].close) / pole[0].close * 100
        if pole_gain_pct < self._min_pole_gain_pct:
            return False

        flag_high = max(bar.high for bar in flag)
        flag_low = min(bar.low for bar in flag)
        flag_range_pct = (flag_high - flag_low) / flag[0].close * 100
        return flag_range_pct <= self._max_flag_range_pct
