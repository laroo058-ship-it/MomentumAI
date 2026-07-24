class AppError(Exception):
    """Base exception for all MomentumAI application errors."""


class ConfigurationError(AppError):
    """Raised when application configuration is missing or invalid."""


class DatabaseError(AppError):
    """Raised for database connection or session errors."""


class RegimeEngineError(AppError):
    """Raised when market regime classification cannot be completed."""
