from sqlalchemy import create_engine
from sqlalchemy.engine import Engine


class Database:
    def __init__(self, database_url: str) -> None:
        self._database_url = database_url
        self._engine: Engine | None = None

    def connect(self) -> None:
        self._engine = create_engine(self._database_url, echo=False)
        self._engine.connect()

    @property
    def engine(self) -> Engine:
        if self._engine is None:
            raise RuntimeError("Database connection has not been established.")
        return self._engine
