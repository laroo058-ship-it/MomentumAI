from datetime import datetime, time

from app.core.logger import logger
from app.core.pipeline import Stage
from app.core.schemas.market_data import IntradayBar
from app.core.schemas.scanner import ScanCandidate
from app.core.trading_day import EASTERN
from app.providers.float_data import FloatDataProvider
from app.providers.market_data import MarketDataProvider
from app.providers.news import NewsProvider

_SESSION_OPEN = time(9, 30)


class MarketDataStage(Stage[str, ScanCandidate]):
    """Fetches daily price history and today's intraday data for each symbol.

    Daily bars back Price/Gap/RVOL filters and `IndicatorEngine`. Intraday bars
    (premarket + regular session) are reduced to two derived facts -- `vwap` and
    `premarket_high` -- rather than carried on the candidate in full, since nothing
    downstream needs the raw intraday series.
    """

    name = "market_data"

    def __init__(
        self,
        market_data: MarketDataProvider,
        *,
        period: str = "3mo",
        interval: str = "1d",
        intraday_interval: str = "1m",
    ) -> None:
        self._market_data = market_data
        self._period = period
        self._interval = interval
        self._intraday_interval = intraday_interval

    def apply(self, symbols: list[str]) -> list[ScanCandidate]:
        results = []
        for symbol in symbols:
            bars = self._market_data.get_price_history(
                symbol, period=self._period, interval=self._interval
            )
            intraday_bars = self._market_data.get_intraday_bars(
                symbol, interval=self._intraday_interval, include_premarket=True
            )
            results.append(
                ScanCandidate(
                    symbol=symbol,
                    bars=bars,
                    vwap=self._compute_vwap(intraday_bars),
                    premarket_high=self._compute_premarket_high(intraday_bars),
                )
            )
        return results

    def _compute_vwap(self, intraday_bars: list[IntradayBar]) -> float | None:
        session_bars = [
            bar for bar in intraday_bars if self._eastern_time(bar.timestamp) >= _SESSION_OPEN
        ]
        total_volume = sum(bar.volume for bar in session_bars)
        if total_volume == 0:
            return None
        typical_price_volume = sum(
            ((bar.high + bar.low + bar.close) / 3) * bar.volume for bar in session_bars
        )
        return typical_price_volume / total_volume

    def _compute_premarket_high(self, intraday_bars: list[IntradayBar]) -> float | None:
        premarket_bars = [
            bar for bar in intraday_bars if self._eastern_time(bar.timestamp) < _SESSION_OPEN
        ]
        if not premarket_bars:
            return None
        return max(bar.high for bar in premarket_bars)

    @staticmethod
    def _eastern_time(timestamp: datetime) -> time:
        if timestamp.tzinfo is not None:
            timestamp = timestamp.astimezone(EASTERN)
        return timestamp.time()


class UniverseBuilderStage(Stage[ScanCandidate, ScanCandidate]):
    """Establishes the working universe: candidates with enough price history to filter on."""

    name = "universe_builder"

    def __init__(self, *, min_bars: int = 2) -> None:
        self._min_bars = min_bars

    def apply(self, candidates: list[ScanCandidate]) -> list[ScanCandidate]:
        return [candidate for candidate in candidates if len(candidate.bars) >= self._min_bars]


class PriceFilter(Stage[ScanCandidate, ScanCandidate]):
    """Keeps candidates whose latest close falls within [min_price, max_price]."""

    name = "price_filter"

    def __init__(self, *, min_price: float = 0.0, max_price: float | None = None) -> None:
        self._min_price = min_price
        self._max_price = max_price

    def apply(self, candidates: list[ScanCandidate]) -> list[ScanCandidate]:
        results = []
        for candidate in candidates:
            price = candidate.bars[-1].close
            if price < self._min_price:
                continue
            if self._max_price is not None and price > self._max_price:
                continue
            results.append(candidate.model_copy(update={"price": price}))
        return results


class GapFilter(Stage[ScanCandidate, ScanCandidate]):
    """Keeps candidates whose overnight gap (open vs. prior close) meets `min_gap_pct`."""

    name = "gap_filter"

    def __init__(self, *, min_gap_pct: float = 2.0) -> None:
        self._min_gap_pct = min_gap_pct

    def apply(self, candidates: list[ScanCandidate]) -> list[ScanCandidate]:
        results = []
        for candidate in candidates:
            if len(candidate.bars) < 2:
                continue
            previous_close = candidate.bars[-2].close
            today_open = candidate.bars[-1].open
            if previous_close == 0:
                continue
            gap_pct = (today_open - previous_close) / previous_close * 100
            if abs(gap_pct) < self._min_gap_pct:
                continue
            results.append(candidate.model_copy(update={"gap_pct": gap_pct}))
        return results


class RVOLFilter(Stage[ScanCandidate, ScanCandidate]):
    """Keeps candidates whose relative volume (today vs. trailing average) meets `min_rvol`."""

    name = "rvol_filter"

    def __init__(self, *, min_rvol: float = 1.5, lookback_days: int = 20) -> None:
        self._min_rvol = min_rvol
        self._lookback_days = lookback_days

    def apply(self, candidates: list[ScanCandidate]) -> list[ScanCandidate]:
        results = []
        for candidate in candidates:
            window = candidate.bars[-(self._lookback_days + 1) :]
            if len(window) < 2:
                continue
            *history, today = window
            average_volume = sum(bar.volume for bar in history) / len(history)
            if average_volume == 0:
                continue
            rvol = today.volume / average_volume
            if rvol < self._min_rvol:
                continue
            results.append(candidate.model_copy(update={"rvol": rvol}))
        return results


class FloatFilter(Stage[ScanCandidate, ScanCandidate]):
    """Attaches share float / shares-outstanding data, keeping candidates within `max_float`.

    Always attempts to attach `shares_float`/`shares_outstanding` (used by
    `MarketCapFilter` and `ScoringEngine`), even when `max_float` is unset -- only
    the exclusion decision is conditional on `max_float`. If the configured
    `FloatDataProvider` raises `NotImplementedError` (i.e. it's still the
    `NullFloatDataProvider` placeholder), this stage logs a warning once and passes
    the affected candidates through with float fields unset.
    """

    name = "float_filter"

    def __init__(self, float_data: FloatDataProvider, *, max_float: int | None = None) -> None:
        self._float_data = float_data
        self._max_float = max_float

    def apply(self, candidates: list[ScanCandidate]) -> list[ScanCandidate]:
        results = []
        unimplemented = False
        for candidate in candidates:
            try:
                data = self._float_data.get_float(candidate.symbol)
            except NotImplementedError:
                unimplemented = True
                results.append(candidate)
                continue
            if self._max_float is not None and data.shares_float > self._max_float:
                continue
            results.append(
                candidate.model_copy(
                    update={
                        "shares_float": data.shares_float,
                        "shares_outstanding": data.shares_outstanding,
                    }
                )
            )

        if unimplemented:
            logger.warning(
                "Float data provider is not implemented; float_filter passed some "
                "candidates through without float data."
            )
        return results


class MarketCapFilter(Stage[ScanCandidate, ScanCandidate]):
    """Attaches market cap (price x shares outstanding), keeping candidates within `max_market_cap`.

    Requires `candidate.price` (from `PriceFilter`) and `candidate.shares_outstanding`
    (from `FloatFilter`); candidates missing either pass through with `market_cap` unset.
    """

    name = "market_cap_filter"

    def __init__(self, *, max_market_cap: float | None = None) -> None:
        self._max_market_cap = max_market_cap

    def apply(self, candidates: list[ScanCandidate]) -> list[ScanCandidate]:
        results = []
        for candidate in candidates:
            if candidate.price is None or candidate.shares_outstanding is None:
                results.append(candidate)
                continue
            market_cap = candidate.price * candidate.shares_outstanding
            if self._max_market_cap is not None and market_cap > self._max_market_cap:
                continue
            results.append(candidate.model_copy(update={"market_cap": market_cap}))
        return results


class NewsFilter(Stage[ScanCandidate, ScanCandidate]):
    """Attaches a catalyst tag from recent headlines, optionally requiring one to survive.

    Always attempts to fetch headlines and tag a catalyst (used by `ScoringEngine`) via
    simple keyword matching against the most recent headline's title -- only the
    exclusion decision is conditional on `require_headline`. If the configured
    `NewsProvider` raises `NotImplementedError` (i.e. it's still `NullNewsProvider`),
    this stage logs a warning once and passes candidates through untagged.
    """

    name = "news_filter"

    _CATALYST_KEYWORDS: dict[str, tuple[str, ...]] = {
        "FDA": ("fda", "clinical trial", "phase 1", "phase 2", "phase 3", "approval"),
        "EARNINGS": ("earnings", "eps", "quarterly results", "guidance"),
        "M&A": ("acquisition", "acquire", "merger", "buyout"),
        "OFFERING": ("offering", "dilution", "priced shares"),
        "UPGRADE": ("upgrade", "price target raised", "initiated coverage"),
    }

    def __init__(
        self, news: NewsProvider, *, require_headline: bool = False, headline_limit: int = 5
    ) -> None:
        self._news = news
        self._require_headline = require_headline
        self._headline_limit = headline_limit

    def apply(self, candidates: list[ScanCandidate]) -> list[ScanCandidate]:
        results = []
        unimplemented = False
        for candidate in candidates:
            try:
                headlines = self._news.get_recent_headlines(
                    candidate.symbol, limit=self._headline_limit
                )
            except NotImplementedError:
                unimplemented = True
                results.append(candidate)
                continue

            if not headlines:
                if self._require_headline:
                    continue
                results.append(candidate)
                continue

            results.append(
                candidate.model_copy(
                    update={
                        "matched_criteria": [*candidate.matched_criteria, "has_recent_news"],
                        "catalyst": self._detect_catalyst(headlines[0].title),
                    }
                )
            )

        if unimplemented:
            logger.warning(
                "News provider is not implemented; news_filter passed some candidates "
                "through untagged."
            )
        return results

    def _detect_catalyst(self, headline: str) -> str | None:
        lowered = headline.lower()
        for tag, keywords in self._CATALYST_KEYWORDS.items():
            if any(keyword in lowered for keyword in keywords):
                return tag
        return None
