from app.providers.interfaces.float_data import FloatData, FloatDataProvider


class NullFloatDataProvider(FloatDataProvider):
    """Placeholder used until a real float-data source is chosen."""

    def get_float(self, symbol: str) -> FloatData:
        raise NotImplementedError("No float data provider is configured yet.")
