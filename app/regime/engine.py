from typing import Dict

from app.core.models import ModelOutput, RegimeData


class RegimeEngine:
    def __init__(self, regime_name: str) -> None:
        self._regime_name = regime_name
        self._config = self._load_regime_config(regime_name)

    def _load_regime_config(self, regime_name: str) -> RegimeData:
        # TODO: replace with a real regime configuration loader
        return RegimeData(name=regime_name, parameters={"threshold": 0.5})

    def run(self) -> ModelOutput:
        # TODO: implement regime logic
        return ModelOutput(success=True, payload={"regime": self._regime_name, "config": self._config.parameters})
