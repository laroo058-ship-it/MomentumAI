from abc import ABC, abstractmethod
from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class CalendarEventType(StrEnum):
    EARNINGS = "earnings"
    DIVIDEND = "dividend"
    ECONOMIC = "economic"


class CalendarEvent(BaseModel):
    """A scheduled market event relevant to a symbol, or the broader market."""

    model_config = ConfigDict(frozen=True)

    symbol: str | None
    event_type: CalendarEventType
    scheduled_at: datetime
    description: str


class CalendarProvider(ABC):
    """Supplies upcoming calendar events (earnings, economic releases, dividends)."""

    @abstractmethod
    def get_upcoming_events(self, symbol: str, *, days_ahead: int = 7) -> list[CalendarEvent]:
        """Return upcoming events for `symbol` within the next `days_ahead` days."""


class NullCalendarProvider(CalendarProvider):
    """Placeholder used until a real calendar source is chosen."""

    def get_upcoming_events(self, symbol: str, *, days_ahead: int = 7) -> list[CalendarEvent]:
        raise NotImplementedError("No calendar provider is configured yet.")
