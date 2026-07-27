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


def test_size_position_command_matches_the_spec_worked_example() -> None:
    result = runner.invoke(
        app,
        [
            "size-position",
            "--account-size",
            "25000",
            "--entry",
            "5.40",
            "--stop",
            "5.10",
            "--risk-pct",
            "1.0",
        ],
    )
    assert result.exit_code == 0
    assert "Shares:          833" in result.stdout
    assert "Total risk:      249.90" in result.stdout


def test_scan_with_aggressive_profile_filters_out_a_default_survivor(monkeypatch) -> None:
    import app.providers.implementations.yahoo as market_data_module

    monkeypatch.setattr(market_data_module.yf, "Ticker", _FakeYFinanceTicker)

    default_result = runner.invoke(app, ["scan", "--symbols", "AAPL"])
    aggressive_result = runner.invoke(app, ["scan", "--symbols", "AAPL", "--profile", "aggressive"])

    assert "AAPL" in default_result.stdout  # ~8% gap clears the default 2% threshold
    assert "No candidates survived" in aggressive_result.stdout  # but not aggressive's 20%


def test_research_profiles_command_lists_the_shipped_profiles() -> None:
    result = runner.invoke(app, ["research-profiles"])
    assert result.exit_code == 0
    assert "default:" in result.stdout
    assert "aggressive:" in result.stdout
    assert "conservative:" in result.stdout
    assert "small_cap:" in result.stdout
    assert "large_cap:" in result.stdout


def test_scan_with_unknown_profile_exits_with_an_error() -> None:
    result = runner.invoke(app, ["scan", "--symbols", "AAPL", "--profile", "nonexistent"])
    assert result.exit_code == 1
    assert "Unknown profile 'nonexistent'" in result.stdout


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
    import app.providers.implementations.yahoo as market_data_module

    monkeypatch.setattr(market_data_module.yf, "Ticker", _FakeYFinanceTicker)

    result = runner.invoke(app, ["scan", "--symbols", "AAPL"])

    assert result.exit_code == 0
    assert "AAPL" in result.stdout


def test_scan_command_with_confidence_prints_breakdown(monkeypatch) -> None:
    import app.providers.implementations.yahoo as market_data_module

    monkeypatch.setattr(market_data_module.yf, "Ticker", _FakeYFinanceTicker)

    result = runner.invoke(
        app, ["scan", "--symbols", "AAPL", "--min-rvol", "0", "--with-confidence"]
    )

    assert result.exit_code == 0
    assert "CONFIDENCE" in result.stdout
    assert "AAPL" in result.stdout


def test_scan_command_with_decision_prints_breakdown(monkeypatch) -> None:
    import app.providers.implementations.yahoo as market_data_module

    monkeypatch.setattr(market_data_module.yf, "Ticker", _FakeYFinanceTicker)

    result = runner.invoke(app, ["scan", "--symbols", "AAPL", "--min-rvol", "0", "--with-decision"])

    assert result.exit_code == 0
    assert "REGIME" in result.stdout
    assert "AAPL" in result.stdout


def test_scan_with_decision_automatically_journals_and_journal_stats_reads_it(
    tmp_path, monkeypatch
) -> None:
    import app.providers.implementations.yahoo as market_data_module

    monkeypatch.setattr(market_data_module.yf, "Ticker", _FakeYFinanceTicker)
    journal_path = str(tmp_path / "journal.jsonl")

    scan_result = runner.invoke(
        app,
        [
            "scan",
            "--symbols",
            "AAPL",
            "--min-rvol",
            "0",
            "--with-decision",
            "--journal-path",
            journal_path,
        ],
    )
    assert scan_result.exit_code == 0
    assert "Journaled 1 decision(s)" in scan_result.stdout
    assert (tmp_path / "journal.jsonl").exists()

    stats_result = runner.invoke(app, ["journal-stats", "--journal-path", journal_path])
    assert stats_result.exit_code == 0
    assert "Total entries:   1" in stats_result.stdout


def test_journal_stats_command_reports_missing_file(tmp_path) -> None:
    missing_path = str(tmp_path / "does-not-exist.jsonl")

    result = runner.invoke(app, ["journal-stats", "--journal-path", missing_path])

    assert result.exit_code == 0
    assert "No journal found" in result.stdout


def test_watchlist_command_prints_report(monkeypatch) -> None:
    import app.providers.implementations.yahoo as market_data_module

    monkeypatch.setattr(market_data_module.yf, "Ticker", _FakeYFinanceTicker)

    result = runner.invoke(app, ["watchlist", "--symbols", "AAPL"])

    assert result.exit_code == 0
    assert "AAPL" in result.stdout
    assert "SCORE" in result.stdout


def test_scan_command_reports_no_survivors(monkeypatch) -> None:
    import app.providers.implementations.yahoo as market_data_module

    class _EmptyTicker(_FakeYFinanceTicker):
        def history(self, *, period: str, interval: str, prepost: bool = False):
            import pandas as pd

            return pd.DataFrame(columns=["Open", "High", "Low", "Close", "Volume"])

    monkeypatch.setattr(market_data_module.yf, "Ticker", _EmptyTicker)

    result = runner.invoke(app, ["scan", "--symbols", "UNKNOWN"])

    assert result.exit_code == 0
    assert "No candidates survived" in result.stdout
