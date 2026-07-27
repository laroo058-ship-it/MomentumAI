from app.config.settings import (
    RegimeSettings,
    RiskSettings,
    ScannerSettings,
    Settings,
    get_settings,
)


def test_defaults() -> None:
    settings = Settings(_env_file=None)
    assert settings.app_name == "MomentumAI"
    assert settings.database_url.startswith("sqlite:///")


def test_env_override(monkeypatch) -> None:
    monkeypatch.setenv("MOMENTUMAI_APP_NAME", "Custom")
    get_settings.cache_clear()
    try:
        settings = get_settings()
        assert settings.app_name == "Custom"
    finally:
        get_settings.cache_clear()


def test_scanner_settings_defaults_are_nested_on_settings() -> None:
    settings = Settings(_env_file=None)
    assert isinstance(settings.scanner, ScannerSettings)
    assert settings.scanner.price_min == 1.0
    assert settings.scanner.gap_weight + settings.scanner.rvol_weight == 40.0


def test_scanner_settings_override_via_nested_env_var(monkeypatch) -> None:
    monkeypatch.setenv("MOMENTUMAI_SCANNER__PRICE_MIN", "2.5")
    get_settings.cache_clear()
    try:
        settings = get_settings()
        assert settings.scanner.price_min == 2.5
    finally:
        get_settings.cache_clear()


def test_scanner_settings_can_be_copied_with_overrides() -> None:
    base = ScannerSettings()
    overridden = base.model_copy(update={"price_min": 5.0})

    assert overridden.price_min == 5.0
    assert overridden.price_max == base.price_max


def test_regime_settings_defaults_are_nested_on_settings() -> None:
    settings = Settings(_env_file=None)
    assert isinstance(settings.regime, RegimeSettings)
    assert settings.regime.trend_threshold == 0.02
    assert settings.regime.volatility_threshold == 0.02


def test_regime_settings_override_via_nested_env_var(monkeypatch) -> None:
    monkeypatch.setenv("MOMENTUMAI_REGIME__TREND_THRESHOLD", "0.05")
    get_settings.cache_clear()
    try:
        settings = get_settings()
        assert settings.regime.trend_threshold == 0.05
    finally:
        get_settings.cache_clear()


def test_risk_settings_defaults_are_nested_on_settings() -> None:
    settings = Settings(_env_file=None)
    assert isinstance(settings.risk, RiskSettings)
    assert settings.risk.max_shares is None
    assert settings.risk.max_position_value is None
