"""`PatternSettings` lives in `app.config.settings` -- the single source of truth every
settings namespace in this codebase follows (see `ScannerSettings`/`ConfidenceSettings`/
`DecisionSettings`/`RiskSettings`). Re-exported here so `app.patterns.settings.PatternSettings`
stays a stable import path for `app.patterns`'s own modules without `app.patterns`
needing anything else from `app.config`.
"""

from app.config.settings import PatternSettings

__all__ = ["PatternSettings"]
