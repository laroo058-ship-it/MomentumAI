from pydantic import BaseModel, ConfigDict

from app.config.settings import ConfidenceSettings, get_settings


class ConfidenceWeights(BaseModel):
    """Every threshold/points value `app.confidence.reasons` evaluates against.

    Defaults here mirror `ConfidenceSettings` so this stays directly usable/testable
    standalone (the same convention `ScoringEngine`'s constructor args follow relative
    to `ScannerSettings`) -- but `ConfidenceEngine`'s default wiring always resolves via
    `from_settings()`, not these literals, so weights come from configuration in
    practice, never from values baked into the engine itself.
    """

    model_config = ConfigDict(frozen=True)

    gap_threshold_pct: float = 30.0
    gap_points: float = 15.0
    rvol_threshold: float = 8.0
    rvol_points: float = 15.0
    float_max: int = 10_000_000
    float_points: float = 15.0
    vwap_points: float = 10.0

    strategy_match_points: float = 15.0
    strategy_win_rate_threshold: float = 60.0
    strategy_win_rate_points: float = 15.0
    strategy_low_win_rate_threshold: float = 40.0

    breadth_min_ratio: float = 0.5

    grade_a_min: float = 90.0
    grade_b_min: float = 75.0
    grade_c_min: float = 60.0
    grade_d_min: float = 40.0

    @classmethod
    def from_settings(cls, settings: ConfidenceSettings | None = None) -> "ConfidenceWeights":
        """Build weights from `ConfidenceSettings` (defaults to `get_settings().confidence`)."""
        resolved = settings if settings is not None else get_settings().confidence
        return cls(**resolved.model_dump())
