from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.exceptions import DatabaseError
from app.database.base import Base


class Database:
    """Owns the SQLAlchemy engine and session factory for a single connection URL."""

    def __init__(self, database_url: str, *, echo: bool = False) -> None:
        self._database_url = database_url
        self._echo = echo
        self._engine: Engine | None = None
        self._session_factory: sessionmaker[Session] | None = None

    def connect(self) -> None:
        """Create the engine and session factory, creating the sqlite directory if needed."""
        self._ensure_sqlite_directory()
        self._engine = create_engine(self._database_url, echo=self._echo)
        self._session_factory = sessionmaker(bind=self._engine, expire_on_commit=False)

    def _ensure_sqlite_directory(self) -> None:
        if not self._database_url.startswith("sqlite:///"):
            return
        db_path = self._database_url.removeprefix("sqlite:///")
        if db_path in ("", ":memory:"):
            return
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    @property
    def engine(self) -> Engine:
        """The connected SQLAlchemy `Engine`; raises `DatabaseError` if not connected."""
        if self._engine is None:
            raise DatabaseError("Database is not connected; call connect() first.")
        return self._engine

    def create_all(self) -> None:
        """Create all tables registered on the shared declarative `Base`."""
        Base.metadata.create_all(self.engine)

    @contextmanager
    def session(self) -> Iterator[Session]:
        """Yield a `Session`, committing on success and rolling back on error."""
        if self._session_factory is None:
            raise DatabaseError("Database is not connected; call connect() first.")
        session = self._session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
