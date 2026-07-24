from app.database.models import RegimeSnapshot
from app.database.session import Database


def test_regime_snapshot_roundtrip() -> None:
    db = Database("sqlite:///:memory:")
    db.connect()
    db.create_all()

    with db.session() as session:
        session.add(
            RegimeSnapshot(
                symbol="AAPL",
                regime="bull",
                confidence=0.8,
                metrics={"total_return": 0.05},
            )
        )

    with db.session() as session:
        snapshot = session.query(RegimeSnapshot).one()
        assert snapshot.symbol == "AAPL"
        assert snapshot.regime == "bull"
        assert snapshot.metrics["total_return"] == 0.05
