from app.config.settings import settings
from app.core.logger import logger
from app.database.database import Database
from app.regime.engine import RegimeEngine


def main() -> None:
    """Start the application."""
    logger.info("Starting app: %s", settings.app_name)

    db = Database(settings.database_url)
    db.connect()

    engine = RegimeEngine(settings.regime_name)
    result = engine.run()
    logger.info("Regime engine result: %s", result)


if __name__ == "__main__":
    main()
