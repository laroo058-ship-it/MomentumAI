from app.config.settings import ScannerSettings
from app.core.pipeline import Pipeline
from app.scanner.pipeline import build_scan_stages
from app.scanner.scoring import to_scan_results
from tests.conftest import make_bar


def test_build_scan_stages_runs_end_to_end_with_injected_market_data(fake_market_data) -> None:
    fake_market_data.bars_by_symbol["WINNER"] = [
        make_bar("2026-07-21", open=10, high=10, low=10, close=10.0, volume=1000),
        make_bar("2026-07-22", open=10.8, high=11, low=10.5, close=10.9, volume=3000),
    ]
    fake_market_data.bars_by_symbol["TOO_EXPENSIVE"] = [
        make_bar("2026-07-21", open=100, high=100, low=100, close=100.0, volume=1000),
        make_bar("2026-07-22", open=108, high=110, low=105, close=109.0, volume=3000),
    ]
    fake_market_data.bars_by_symbol["NO_GAP"] = [
        make_bar("2026-07-21", open=10, high=10, low=10, close=10.0, volume=1000),
        make_bar("2026-07-22", open=10.02, high=10.1, low=10.0, close=10.05, volume=1000),
    ]

    settings = ScannerSettings(price_min=1.0, price_max=20.0, gap_min_pct=2.0, rvol_min=0.0)
    stages = build_scan_stages(market_data=fake_market_data, settings=settings)
    pipeline = Pipeline(stages)

    survivors = pipeline.run(["WINNER", "TOO_EXPENSIVE", "NO_GAP"])
    results = to_scan_results(survivors)

    assert [result.symbol for result in results] == ["WINNER"]


def test_build_scan_stages_stops_early_when_universe_is_empty(fake_market_data) -> None:
    stages = build_scan_stages(market_data=fake_market_data)
    pipeline = Pipeline(stages)

    assert pipeline.run(["UNKNOWN"]) == []


def test_build_scan_stages_defaults_to_real_market_data_provider() -> None:
    from app.scanner.stages import MarketDataStage

    stages = build_scan_stages()

    assert isinstance(stages[0], MarketDataStage)


def test_build_scan_stages_reads_configured_defaults_when_no_settings_passed(
    fake_market_data, monkeypatch
) -> None:
    from app.config.settings import get_settings

    fake_market_data.bars_by_symbol["CHEAP"] = [
        make_bar("2026-07-21", open=5.0, high=5.0, low=5.0, close=5.0, volume=1000),
        make_bar("2026-07-22", open=5.0, high=5.0, low=5.0, close=5.0, volume=1000),
    ]
    monkeypatch.setenv("MOMENTUMAI_SCANNER__PRICE_MIN", "10")
    get_settings.cache_clear()
    try:
        stages = build_scan_stages(market_data=fake_market_data)
        # price 5.0 fails the configured (env-overridden) price_min of 10
        assert Pipeline(stages).run(["CHEAP"]) == []
    finally:
        get_settings.cache_clear()
