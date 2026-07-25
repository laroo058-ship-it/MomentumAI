from app.config.settings import ScannerSettings, get_settings
from app.core.pipeline import Pipeline
from app.planner.trade_planner import TradePlannerStage
from app.providers.interfaces.float_data import FloatDataProvider
from app.providers.interfaces.market_data import MarketDataProvider
from app.providers.interfaces.news import NewsProvider
from app.scanner.pipeline import build_scan_stages


def build_momentum_pipeline(
    *,
    market_data: MarketDataProvider | None = None,
    float_data: FloatDataProvider | None = None,
    news: NewsProvider | None = None,
    settings: ScannerSettings | None = None,
) -> Pipeline:
    """The full MomentumAI pipeline: Market Data -> ... -> Pattern Engine -> Trade Planner.

    `Pipeline.run(symbols)` takes a starting universe of ticker symbols and returns a
    list of `Trade` plans -- ideas only, no broker/order integration. Every stage plugs
    into the same generic `app.core.pipeline.Pipeline` engine; swap, reorder, or drop
    stages by editing the list this function builds.

    Every threshold/weight -- scanning and trade planning alike -- comes from `settings`
    (defaults to `get_settings().scanner`); pass a modified `ScannerSettings` to override.
    """
    scanner_settings = settings or get_settings().scanner
    stages = [
        *build_scan_stages(
            market_data=market_data,
            float_data=float_data,
            news=news,
            settings=scanner_settings,
        ),
        TradePlannerStage(
            stop_pct=scanner_settings.trade_stop_pct,
            reward_multiple=scanner_settings.trade_reward_multiple,
            account_equity=scanner_settings.trade_account_equity,
            risk_pct_per_trade=scanner_settings.trade_risk_pct_per_trade,
            min_score=scanner_settings.trade_min_score,
        ),
    ]
    return Pipeline(stages)
