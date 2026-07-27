from app.providers.interfaces.calendar import CalendarEvent, CalendarProvider


class NullCalendarProvider(CalendarProvider):
    """Placeholder used until a real calendar source is chosen."""

    def get_upcoming_events(self, symbol: str, *, days_ahead: int = 7) -> list[CalendarEvent]:
        """Always raises -- no calendar data source is configured yet."""
        raise NotImplementedError("No calendar provider is configured yet.")
