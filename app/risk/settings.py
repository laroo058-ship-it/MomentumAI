"""`RiskSettings` lives in `app.config.settings` -- the single source of truth every
settings namespace in this codebase follows (see `ScannerSettings`/`ConfidenceSettings`/
`DecisionSettings`). Re-exported here so `app.risk.settings.RiskSettings` stays a stable
import path for `app.risk`'s own modules (`position_sizer.py`, `__init__.py`) without
`app.risk` needing to import `app.config` itself.
"""

from app.config.settings import RiskSettings

__all__ = ["RiskSettings"]
