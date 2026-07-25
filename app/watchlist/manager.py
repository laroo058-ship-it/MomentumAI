from datetime import UTC, datetime

from app.config.settings import ScannerSettings, get_settings
from app.core.logger import logger
from app.core.schemas.scanner import ScanCandidate
from app.core.schemas.watchlist import Alert, WatchlistEntry, WatchlistIndicators
from app.core.trading_day import TradingDayEngine
from app.providers.interfaces.market_data import MarketDataProvider
from app.scanner.indicators import IndicatorEngine
from app.strategy.base import Strategy
from app.watchlist.alerts import AlertEngine
from app.watchlist.candidate import rank_candidates
from app.watchlist.history import WatchlistHistory
from app.watchlist.quote_cache import QuoteCache
from app.watchlist.scoring import WatchlistScorer


class WatchlistManager:
    """Owns the active watchlist: adding/removing symbols and tracking their state
    live through the trading day, after they've already survived a scan.

    Ties together a `QuoteCache` (live price), the scanner's `IndicatorEngine`
    (reused, not duplicated -- EMA9/EMA20/ATR), a `WatchlistScorer` (explainable
    score + reasons), and an `AlertEngine` (rule-based, no delivery). The market
    data provider stays abstract (`MarketDataProvider`, injected) -- this requires
    no broker/live-order integration, only whatever bar/quote source is configured.

    `refresh()` returns entries ranked by score, highest first (`app.watchlist.candidate
    .rank_candidates`). Pass a `history` to also record every refresh for later lookup
    (`WatchlistHistory.for_symbol()`/`.latest()`).
    """

    def __init__(
        self,
        market_data: MarketDataProvider,
        *,
        quote_cache: QuoteCache | None = None,
        indicator_engine: IndicatorEngine | None = None,
        scorer: WatchlistScorer | None = None,
        alert_engine: AlertEngine | None = None,
        strategy: Strategy | None = None,
        trading_day_engine: TradingDayEngine | None = None,
        history: WatchlistHistory | None = None,
        bar_period: str = "3mo",
        bar_interval: str = "1d",
    ) -> None:
        self._market_data = market_data
        self._quote_cache = quote_cache or QuoteCache(market_data)
        self._indicator_engine = indicator_engine or IndicatorEngine()
        self._scorer = scorer or WatchlistScorer()
        self._alert_engine = alert_engine or AlertEngine(rules=[])
        self._strategy = strategy
        self._trading_day_engine = trading_day_engine or TradingDayEngine()
        self._history = history
        self._bar_period = bar_period
        self._bar_interval = bar_interval
        self._symbols: set[str] = set()

    def add_symbol(self, symbol: str) -> None:
        """Add `symbol` to the tracked set (case-insensitive, no-op if already present)."""
        self._symbols.add(symbol.upper())
        logger.debug("Added {} to watchlist", symbol.upper())

    def remove_symbol(self, symbol: str) -> None:
        """Remove `symbol` from the tracked set (no-op if not present)."""
        self._symbols.discard(symbol.upper())
        logger.debug("Removed {} from watchlist", symbol.upper())

    @property
    def symbols(self) -> list[str]:
        """Every tracked symbol, alphabetically sorted."""
        return sorted(self._symbols)

    def refresh(self, *, now: datetime | None = None) -> list[WatchlistEntry]:
        """Fetch fresh quotes/indicators for every watched symbol, re-score them, and
        return them ranked by score, highest first."""
        moment = now or datetime.now(UTC)
        entries = rank_candidates([self._build_entry(symbol, moment) for symbol in self.symbols])
        if self._history is not None:
            self._history.record_all(entries)
        logger.info("Refreshed watchlist: {} symbol(s)", len(entries))
        return entries

    def get_alerts(self, *, now: datetime | None = None) -> list[Alert]:
        """Refresh the watchlist and return every alert that fires right now."""
        moment = now or datetime.now(UTC)
        entries = self.refresh(now=moment)
        return self._alert_engine.evaluate(entries, now=moment)

    def _build_entry(self, symbol: str, now: datetime) -> WatchlistEntry:
        quote = self._quote_cache.get_quote(symbol)
        bars = self._market_data.get_price_history(
            symbol, period=self._bar_period, interval=self._bar_interval
        )
        [indicator_candidate] = self._indicator_engine.apply(
            [ScanCandidate(symbol=symbol, bars=bars)]
        )
        indicators = WatchlistIndicators(
            ema9=indicator_candidate.ema9,
            ema20=indicator_candidate.ema20,
            atr=indicator_candidate.atr,
        )

        score, reasons = self._scorer.score(quote, indicators)

        can_trade = None
        if self._strategy is not None:
            session = self._trading_day_engine.get_session(now)
            can_trade = self._strategy.can_trade(session)

        return WatchlistEntry(
            symbol=symbol,
            quote=quote,
            indicators=indicators,
            score=score,
            reasons=reasons,
            can_trade=can_trade,
            timestamp=now,
        )


def build_watchlist_manager(
    market_data: MarketDataProvider,
    *,
    settings: ScannerSettings | None = None,
    quote_cache: QuoteCache | None = None,
    indicator_engine: IndicatorEngine | None = None,
    alert_engine: AlertEngine | None = None,
    strategy: Strategy | None = None,
    trading_day_engine: TradingDayEngine | None = None,
    history: WatchlistHistory | None = None,
) -> WatchlistManager:
    """Build a `WatchlistManager` with its `WatchlistScorer` weights resolved from
    `settings` (defaults to `get_settings().scanner`) -- matching the same
    composition-root pattern as `app.scanner.pipeline.build_scan_stages()`: nothing
    here is a bare literal.
    """
    scanner_settings = settings or get_settings().scanner
    scorer = WatchlistScorer(
        above_ema9_points=scanner_settings.watchlist_above_ema9_points,
        above_ema20_points=scanner_settings.watchlist_above_ema20_points,
        bullish_alignment_points=scanner_settings.watchlist_bullish_alignment_points,
    )
    return WatchlistManager(
        market_data,
        quote_cache=quote_cache,
        indicator_engine=indicator_engine,
        scorer=scorer,
        alert_engine=alert_engine,
        strategy=strategy,
        trading_day_engine=trading_day_engine,
        history=history,
    )
