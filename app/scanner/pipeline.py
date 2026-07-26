from app.config.settings import PatternSettings, ScannerSettings, get_settings
from app.core.pipeline import Stage
from app.providers.implementations.null_float_data import NullFloatDataProvider
from app.providers.implementations.null_news import NullNewsProvider
from app.providers.implementations.yahoo import YahooMarketDataProvider
from app.providers.interfaces.float_data import FloatDataProvider
from app.providers.interfaces.market_data import MarketDataProvider
from app.providers.interfaces.news import NewsProvider
from app.scanner.indicators import IndicatorEngine
from app.scanner.pattern_engine import PatternTaggingStage
from app.scanner.scoring import ScoringEngine
from app.scanner.stages import (
    FloatFilter,
    GapFilter,
    MarketCapFilter,
    MarketDataStage,
    NewsFilter,
    PriceFilter,
    RVOLFilter,
    UniverseBuilderStage,
)


def build_scan_stages(
    *,
    market_data: MarketDataProvider | None = None,
    float_data: FloatDataProvider | None = None,
    news: NewsProvider | None = None,
    settings: ScannerSettings | None = None,
    pattern_settings: PatternSettings | None = None,
) -> list[Stage]:
    """Market Data -> Universe Builder -> Price -> Gap -> RVOL -> Float -> Market Cap
    -> News -> Scoring -> Indicator Engine -> Pattern Engine.

    Every threshold and weight comes from `settings` (defaults to
    `get_settings().scanner`, itself overridable via `MOMENTUMAI_SCANNER__*` env vars) --
    nothing here is a bare literal. Pass a modified `ScannerSettings` (e.g.
    `get_settings().scanner.model_copy(update={"price_min": 2.0})`) to override just
    what you need, in tests or at the call site. Pattern detection thresholds are a
    separate settings namespace, `PatternSettings` (defaults to `get_settings().patterns`)
    -- see `app.patterns`/`PatternTaggingStage`.

    Defaults to real market data (`YahooMarketDataProvider`) and Null float/news
    providers -- pass `market_data`/`float_data`/`news` to inject alternatives (e.g. fakes
    in tests, or a real provider once float/news data sources are chosen).

    Returns a plain list of stages -- plug it into `app.core.pipeline.Pipeline` directly,
    or extend it (e.g. with a `TradePlannerStage`) before doing so.
    """
    scanner_settings = settings or get_settings().scanner
    resolved_pattern_settings = pattern_settings or get_settings().patterns
    market_data_provider = market_data or YahooMarketDataProvider()
    float_data_provider = float_data or NullFloatDataProvider()
    news_provider = news or NullNewsProvider()

    return [
        MarketDataStage(market_data_provider),
        UniverseBuilderStage(min_bars=scanner_settings.universe_min_bars),
        PriceFilter(min_price=scanner_settings.price_min, max_price=scanner_settings.price_max),
        GapFilter(min_gap_pct=scanner_settings.gap_min_pct),
        RVOLFilter(
            min_rvol=scanner_settings.rvol_min, lookback_days=scanner_settings.rvol_lookback_days
        ),
        FloatFilter(float_data_provider, max_float=scanner_settings.float_max),
        MarketCapFilter(max_market_cap=scanner_settings.market_cap_max),
        NewsFilter(
            news_provider,
            require_headline=scanner_settings.news_require_headline,
            headline_limit=scanner_settings.news_headline_limit,
        ),
        ScoringEngine(
            gap_weight=scanner_settings.gap_weight,
            gap_reference_pct=scanner_settings.gap_reference_pct,
            rvol_weight=scanner_settings.rvol_weight,
            rvol_reference=scanner_settings.rvol_reference,
            float_weight=scanner_settings.float_weight,
            float_full_points_max=scanner_settings.float_full_points_max,
            float_zero_points_at=scanner_settings.float_zero_points_at,
            market_cap_weight=scanner_settings.market_cap_weight,
            market_cap_full_points_max=scanner_settings.market_cap_full_points_max,
            market_cap_zero_points_at=scanner_settings.market_cap_zero_points_at,
            news_weight=scanner_settings.news_weight,
            vwap_weight=scanner_settings.vwap_weight,
            pattern_points_per_match=scanner_settings.pattern_points_per_match,
            pattern_weight_cap=scanner_settings.pattern_weight_cap,
        ),
        IndicatorEngine(
            ema_short=scanner_settings.ema_short,
            ema_long=scanner_settings.ema_long,
            atr_period=scanner_settings.atr_period,
        ),
        PatternTaggingStage(
            high_lookback=resolved_pattern_settings.new_high_lookback,
            range_lookback=resolved_pattern_settings.range_breakout_lookback,
            higher_highs_higher_lows_window=resolved_pattern_settings.higher_highs_higher_lows_window,
            pole_bars=resolved_pattern_settings.bull_flag_pole_bars,
            flag_bars=resolved_pattern_settings.bull_flag_flag_bars,
            min_pole_gain_pct=resolved_pattern_settings.bull_flag_min_pole_gain_pct,
            max_flag_range_pct=resolved_pattern_settings.bull_flag_max_flag_range_pct,
        ),
    ]
