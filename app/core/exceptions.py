class AppError(Exception):
    """Base exception for all MomentumAI application errors."""


class DatabaseError(AppError):
    """Raised for database connection or session errors."""
