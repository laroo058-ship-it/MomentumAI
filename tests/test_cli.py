from typer.testing import CliRunner

from app.main import app

runner = CliRunner()


def test_show_config_command() -> None:
    result = runner.invoke(app, ["show-config"])
    assert result.exit_code == 0
    assert "app_name=MomentumAI" in result.stdout


def test_classify_command() -> None:
    result = runner.invoke(app, ["classify", "AAPL", "--prices", "100,101,102,103,104"])
    assert result.exit_code == 0
    assert "AAPL: bull" in result.stdout


def test_init_db_command(tmp_path, monkeypatch) -> None:
    from app.config.settings import get_settings

    db_path = tmp_path / "test.db"
    monkeypatch.setenv("MOMENTUMAI_DATABASE_URL", f"sqlite:///{db_path}")
    get_settings.cache_clear()
    try:
        result = runner.invoke(app, ["init-db"])
        assert result.exit_code == 0
        assert db_path.exists()
    finally:
        get_settings.cache_clear()


class _FakeYFinanceTicker:
    """Stands in for yfinance.Ticker so `scan` doesn't hit the network in tests."""

    def __init__(self, symbol: str) -> None:
        self.symbol = symbol

    def history(self, *, period: str, interval: str, prepost: bool = False):
        import pandas as pd

        if interval == "1d":
            index = pd.to_datetime(["2026-07-21", "2026-07-22"])
            return pd.DataFrame(
                {
                    "Open": [10.0, 10.8],
                    "High": [10.0, 11.0],
                    "Low": [10.0, 10.5],
                    "Close": [10.0, 10.9],
                    "Volume": [1000, 3000],
                },
                index=index,
            )
        return pd.DataFrame(columns=["Open", "High", "Low", "Close", "Volume"])


def test_scan_command_prints_report_for_a_qualifying_symbol(monkeypatch) -> None:
    import app.providers.market_data as market_data_module

    monkeypatch.setattr(market_data_module.yf, "Ticker", _FakeYFinanceTicker)

    result = runner.invoke(app, ["scan", "--symbols", "AAPL"])

    assert result.exit_code == 0
    assert "AAPL" in result.stdout


def test_scan_command_reports_no_survivors(monkeypatch) -> None:
    import app.providers.market_data as market_data_module

    class _EmptyTicker(_FakeYFinanceTicker):
        def history(self, *, period: str, interval: str, prepost: bool = False):
            import pandas as pd

            return pd.DataFrame(columns=["Open", "High", "Low", "Close", "Volume"])

    monkeypatch.setattr(market_data_module.yf, "Ticker", _EmptyTicker)

    result = runner.invoke(app, ["scan", "--symbols", "UNKNOWN"])

    assert result.exit_code == 0
    assert "No candidates survived" in result.stdout
