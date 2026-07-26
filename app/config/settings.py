from functools import lru_cache

from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class RegimeSettings(BaseModel):
    """Every threshold `MarketRegimeEngine` uses, overridable via env vars.

    Env vars use the `MOMENTUMAI_REGIME__` prefix, e.g.
    `MOMENTUMAI_REGIME__TREND_THRESHOLD=0.03`. Mirrors `ScannerSettings`:
    `MarketRegimeEngine`'s constructor keeps its own matching defaults so it stays
    directly usable/testable standalone, but `momentumai classify` resolves from here.
    """

    trend_threshold: float = 0.02
    volatility_threshold: float = 0.02


class ScannerSettings(BaseModel):
    """Every threshold/weight the scanner pipeline uses, overridable via env vars.

    Env vars use the `MOMENTUMAI_SCANNER__` prefix, e.g. `MOMENTUMAI_SCANNER__PRICE_MIN=2.5`.
    Defaults here are the pipeline's actual defaults -- stage classes keep their own
    constructor defaults too (so they stay directly usable/testable standalone), but
    `build_scan_stages()`/`build_momentum_pipeline()` always resolve from here, not from
    literals in their own signatures.

    Pattern detection thresholds used to live here (`pattern_high_lookback` etc.) but
    moved to `PatternSettings` when the scanner's pattern tagging was consolidated onto
    `app.patterns`' detectors -- see `PatternSettings` below and
    `app.scanner.pattern_engine.PatternTaggingStage`.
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
    opening_range_minutes: int = 5
    support_resistance_lookback: int = 20

    # Watchlist Scoring (WatchlistScorer; default weights sum to 100)
    watchlist_above_ema9_points: float = 35.0
    watchlist_above_ema20_points: float = 35.0
    watchlist_bullish_alignment_points: float = 30.0

    # Trade Planner
    trade_stop_pct: float = 0.03
    trade_reward_multiple: float = 2.0
    trade_account_equity: float = 100_000.0
    trade_risk_pct_per_trade: float = 0.01
    trade_min_score: float = 0.0


class ConfidenceSettings(BaseModel):
    """Every threshold/points value the Confidence Engine uses, overridable via env vars.

    Env vars use the `MOMENTUMAI_CONFIDENCE__` prefix, e.g.
    `MOMENTUMAI_CONFIDENCE__GAP_THRESHOLD_PCT=25`. Mirrors `ScannerSettings`: defaults
    here are the engine's actual defaults, and `app.confidence.weights.ConfidenceWeights`
    keeps its own matching constructor defaults so it stays directly usable/testable
    standalone -- but `ConfidenceEngine`'s default wiring always resolves from here.
    """

    # Gap / RVOL / Float / VWAP reason thresholds
    gap_threshold_pct: float = 30.0
    gap_points: float = 15.0
    rvol_threshold: float = 8.0
    rvol_points: float = 15.0
    float_max: int = 10_000_000
    float_points: float = 15.0
    vwap_points: float = 10.0

    # Strategy match / win rate reason thresholds
    strategy_match_points: float = 15.0
    strategy_win_rate_threshold: float = 60.0
    strategy_win_rate_points: float = 15.0
    strategy_low_win_rate_threshold: float = 40.0

    # Market breadth warning
    breadth_min_ratio: float = 0.5

    # Letter grade cutoffs, applied to the clamped 0-100 confidence score
    grade_a_min: float = 90.0
    grade_b_min: float = 75.0
    grade_c_min: float = 60.0
    grade_d_min: float = 40.0


class DecisionSettings(BaseModel):
    """Every threshold the Decision Engine uses, overridable via env vars.

    Env vars use the `MOMENTUMAI_DECISION__` prefix, e.g.
    `MOMENTUMAI_DECISION__STOP_PCT=0.05`. Mirrors `ConfidenceSettings`: defaults here are
    the engine's actual defaults; `DecisionEngine`'s default wiring always resolves from
    here unless a `DecisionSettings` is passed explicitly.
    """

    # Entry/stop/target levels -- long-only, same convention as TradePlannerStage
    stop_pct: float = 0.03
    reward_multiples: list[float] = Field(default_factory=lambda: [1.0, 2.0, 3.0])

    # Gates: entry/stop/targets are withheld (left None/empty) unless all pass
    min_confidence_for_entry: float = 60.0

    # Regime heuristic: ATR/price at or above this ratio -> HIGH_VOLATILITY
    high_volatility_atr_ratio: float = 0.05


class RiskSettings(BaseModel):
    """Every cap `PositionSizer` applies on top of the risk-based share count --
    both `None` (uncapped) by default, so the worked examples (e.g. the
    $25,000-account/1%-risk 833-share example in the roadmap) come out unmodified
    unless a cap is configured.

    Env vars use the `MOMENTUMAI_RISK__` prefix. Defined here, not in `app/risk/`,
    so every settings namespace has one single source of truth (see `ScannerSettings`,
    `ConfidenceSettings`, `DecisionSettings` above) -- `app/risk/settings.py` re-exports
    this class rather than redefining it, so `app.risk` still never has to import
    `app.config` itself (`PositionSizer` resolves a `RiskSettings` passed in by the
    caller, never `get_settings()` directly).
    """

    max_shares: int | None = None
    max_position_value: float | None = None


class PatternSettings(BaseModel):
    """Every threshold every `app.patterns` detector uses, overridable via env vars --
    the single settings surface for pattern detection, whether a detector is part of
    the original 8-pattern research library or was consolidated in from the scanner's
    own pattern tagging (New High, Higher-Highs/Higher-Lows, Range Breakout -- Bull
    Flag existed in both and only needed one copy of its thresholds).

    Env vars use the `MOMENTUMAI_PATTERNS__` prefix. Defined here, not in
    `app/patterns/`, so `app.patterns` stays a leaf package (same convention as
    `RiskSettings` above) -- each detector's constructor keeps its own matching
    defaults so it stays directly usable/testable standalone, but
    `build_pattern_registry()` resolves from here. These are deliberately simple v1
    heuristics (see each detector's docstring) -- not tuned/backtested thresholds.
    """

    # New High: the latest bar's high is the highest in the lookback window
    new_high_lookback: int = 20

    # Higher-Highs/Higher-Lows: N consecutive bars of rising highs and rising lows
    higher_highs_higher_lows_window: int = 3

    # Range Breakout: today's close clears the prior lookback window's high
    range_breakout_lookback: int = 10

    # Bull Flag: a sharp prior rally (pole) then a tight consolidation (flag)
    bull_flag_pole_bars: int = 5
    bull_flag_flag_bars: int = 3
    bull_flag_min_pole_gain_pct: float = 15.0
    bull_flag_max_flag_range_pct: float = 5.0

    # Opening Range Breakout: price clears the opening range high by a margin
    orb_min_breakout_pct: float = 0.0

    # VWAP Bounce: a recent dip to/below VWAP followed by reclaiming it
    vwap_bounce_max_distance_pct: float = 1.0

    # Gap and Go: a large overnight gap that's still holding above today's open
    gap_and_go_min_gap_pct: float = 10.0

    # EMA Pullback: an uptrend (EMA9 > EMA20) with price pulled back near EMA9
    ema_pullback_max_distance_pct: float = 2.0

    # High Tight Flag: an extreme rally (much larger than Bull Flag's) then a
    # loose consolidation
    high_tight_flag_pole_bars: int = 20
    high_tight_flag_flag_bars: int = 10
    high_tight_flag_min_pole_gain_pct: float = 100.0
    high_tight_flag_max_flag_range_pct: float = 25.0

    # Flat Top Breakout: repeated highs at (roughly) the same level, then a breakout
    flat_top_lookback: int = 20
    flat_top_tolerance_pct: float = 2.0
    flat_top_min_touches: int = 2

    # ABCD: a swing low (A) -> high (B) -> Fibonacci retracement low (C) -> a
    # projected D leg roughly the same size as the A-B leg
    abcd_swing_window: int = 10
    abcd_min_retracement_pct: float = 38.2
    abcd_max_retracement_pct: float = 78.6
    abcd_projection_tolerance_pct: float = 15.0


class StrategySettings(BaseModel):
    """Every threshold the Strategy Evaluation Engine uses, overridable via env vars.

    Env vars use the `MOMENTUMAI_STRATEGY__` prefix. Defined here, not in
    `app/strategy/`, so the strategy package's placeholder library stays directly
    testable standalone with its own matching constructor defaults, same convention
    as `RiskSettings`/`PatternSettings` above -- `build_strategy_registry()` resolves
    from here.
    """

    regime_mismatch_penalty: float = 30.0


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
    regime: RegimeSettings = Field(default_factory=RegimeSettings)
    scanner: ScannerSettings = Field(default_factory=ScannerSettings)
    confidence: ConfidenceSettings = Field(default_factory=ConfidenceSettings)
    decision: DecisionSettings = Field(default_factory=DecisionSettings)
    risk: RiskSettings = Field(default_factory=RiskSettings)
    patterns: PatternSettings = Field(default_factory=PatternSettings)
    strategy: StrategySettings = Field(default_factory=StrategySettings)


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings instance, cached after first access."""
    return Settings()


settings = get_settings()
