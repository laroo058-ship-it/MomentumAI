from functools import lru_cache

from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ScannerSettings(BaseModel):
    """Every threshold/weight the scanner pipeline uses, overridable via env vars.

    Env vars use the `MOMENTUMAI_SCANNER__` prefix, e.g. `MOMENTUMAI_SCANNER__PRICE_MIN=2.5`.
    Defaults here are the pipeline's actual defaults -- stage classes keep their own
    constructor defaults too (so they stay directly usable/testable standalone), but
    `build_scan_stages()`/`build_momentum_pipeline()` always resolve from here, not from
    literals in their own signatures.
    """

    # Universe / Price / Gap / RVOL
    universe_min_bars: int = 2
    price_min: float = 1.0
    price_max: float | None = 20.0
    gap_min_pct: float = 2.0
    rvol_min: float = 1.5
    rvol_lookback_days: int = 20

    # Float / Market Cap / News
    float_max: int | None = None
    market_cap_max: float | None = None
    news_require_headline: bool = False
    news_headline_limit: int = 5

    # Scoring weights (default weights sum to 100)
    gap_weight: float = 20.0
    gap_reference_pct: float = 50.0
    rvol_weight: float = 20.0
    rvol_reference: float = 20.0
    float_weight: float = 15.0
    float_full_points_max: int = 10_000_000
    float_zero_points_at: int = 50_000_000
    market_cap_weight: float = 10.0
    market_cap_full_points_max: float = 50_000_000.0
    market_cap_zero_points_at: float = 500_000_000.0
    news_weight: float = 10.0
    vwap_weight: float = 10.0
    pattern_points_per_match: float = 5.0
    pattern_weight_cap: float = 15.0

    # Indicator Engine
    ema_short: int = 9
    ema_long: int = 20
    atr_period: int = 14

    # Pattern Engine
    pattern_high_lookback: int = 20
    pattern_range_lookback: int = 10
    pattern_pole_bars: int = 5
    pattern_flag_bars: int = 3
    pattern_min_pole_gain_pct: float = 15.0
    pattern_max_flag_range_pct: float = 5.0

    # Trade Planner
    trade_stop_pct: float = 0.03
    trade_reward_multiple: float = 2.0
    trade_account_equity: float = 100_000.0
    trade_risk_pct_per_trade: float = 0.01
    trade_min_score: float = 0.0


class Settings(BaseSettings):
    """Application configuration, sourced from environment variables and `.env`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="MOMENTUMAI_",
        env_nested_delimiter="__",
        extra="ignore",
    )

    app_name: str = "MomentumAI"
    environment: str = "development"
    log_level: str = "INFO"
    log_dir: str = "data/logs"
    database_url: str = "sqlite:///./data/app.db"
    scanner: ScannerSettings = Field(default_factory=ScannerSettings)


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings instance, cached after first access."""
    return Settings()


settings = get_settings()
