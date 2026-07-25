from pydantic import BaseModel


class RiskSettings(BaseModel):
    """Every cap `PositionSizer` applies on top of the risk-based share count --
    both `None` (uncapped) by default, so the worked examples (e.g. the
    $25,000-account/1%-risk 833-share example in the roadmap) come out unmodified
    unless a cap is configured.

    Not wired into the central `Settings`/`get_settings()` (`app/config/settings.py`)
    by `PositionSizer` itself -- `Settings.risk` re-exports this class so it's still
    discoverable via `show-config` and overridable via `MOMENTUMAI_RISK__...` env vars,
    but `app.risk` never imports `app.config`, so callers resolve `get_settings().risk`
    and pass it in explicitly. Keeps `app.risk` a self-contained leaf package, same as
    `app.regime`.
    """

    max_shares: int | None = None
    max_position_value: float | None = None
