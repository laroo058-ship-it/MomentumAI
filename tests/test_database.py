import pytest
from sqlalchemy import text

from app.core.exceptions import DatabaseError
from app.database.session import Database


def test_engine_raises_before_connect() -> None:
    db = Database("sqlite:///:memory:")
    with pytest.raises(DatabaseError):
        _ = db.engine


def test_session_raises_before_connect() -> None:
    db = Database("sqlite:///:memory:")
    with pytest.raises(DatabaseError), db.session():
        pass


def test_connect_and_session_roundtrip() -> None:
    db = Database("sqlite:///:memory:")
    db.connect()
    with db.session() as session:
        result = session.execute(text("select 1")).scalar_one()
        assert result == 1


def test_session_rolls_back_on_error() -> None:
    db = Database("sqlite:///:memory:")
    db.connect()
    with pytest.raises(ValueError), db.session():
        raise ValueError("boom")
