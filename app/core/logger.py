import sys
from pathlib import Path

from loguru import logger

from app.config.settings import get_settings

_CONSOLE_FORMAT = (
    "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | "
    "<cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>"
)


def configure_logger() -> None:
    """(Re)configure the shared Loguru sinks from the current settings."""
    settings = get_settings()
    log_dir = Path(settings.log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)

    logger.remove()
    logger.add(sys.stderr, level=settings.log_level, format=_CONSOLE_FORMAT)
    logger.add(
        log_dir / "app.log",
        level=settings.log_level,
        rotation="10 MB",
        retention="10 days",
        enqueue=True,
    )


configure_logger()

__all__ = ["logger", "configure_logger"]
