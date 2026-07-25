from app.config.settings import Settings
from app.risk.settings import RiskSettings


def test_caps_default_to_uncapped() -> None:
    settings = RiskSettings()
    assert settings.max_shares is None
    assert settings.max_position_value is None


def test_caps_are_configurable() -> None:
    settings = RiskSettings(max_shares=500, max_position_value=10_000.0)
    assert settings.max_shares == 500
    assert settings.max_position_value == 10_000.0


def test_risk_settings_is_reachable_from_central_settings() -> None:
    settings = Settings()
    assert settings.risk == RiskSettings()
