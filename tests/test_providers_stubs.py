import pytest

from app.providers.calendar import NullCalendarProvider
from app.providers.float_data import NullFloatDataProvider
from app.providers.news import NullNewsProvider


def test_null_news_provider_raises() -> None:
    with pytest.raises(NotImplementedError):
        NullNewsProvider().get_recent_headlines("AAPL")


def test_null_float_data_provider_raises() -> None:
    with pytest.raises(NotImplementedError):
        NullFloatDataProvider().get_float("AAPL")


def test_null_calendar_provider_raises() -> None:
    with pytest.raises(NotImplementedError):
        NullCalendarProvider().get_upcoming_events("AAPL")
