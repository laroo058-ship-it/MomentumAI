from datetime import datetime, time
from zoneinfo import ZoneInfo

from app.core.schemas.session import MarketSession

EASTERN = ZoneInfo("America/New_York")

_SESSION_BOUNDARIES: list[tuple[time, time, MarketSession]] = [
    (time(4, 0), time(7, 0), MarketSession.EARLY_PREMARKET),
    (time(7, 0), time(9, 30), MarketSession.MAIN_PREMARKET),
    (time(9, 30), time(10, 0), MarketSession.OPENING_DRIVE),
    (time(10, 0), time(11, 0), MarketSession.MOMENTUM_WINDOW),
    (time(11, 0), time(13, 0), MarketSession.LUNCH),
    (time(13, 0), time(15, 30), MarketSession.AFTERNOON),
    (time(15, 30), time(16, 0), MarketSession.POWER_HOUR),
]


class TradingDayEngine:
    """Resolves a point in time to a `MarketSession`, in US/Eastern time.

    Each boundary is a half-open interval [start, end). Weekends and anything
    outside 4:00-16:00 resolve to `CLOSED`. This doesn't account for US market
    holidays -- only the daily time-of-day/weekday structure.

    A timezone-aware `now` is converted to US/Eastern. A naive `now` is assumed to
    already represent US/Eastern wall-clock time.
    """

    def get_session(self, now: datetime | None = None) -> MarketSession:
        """Resolve `now` (defaults to the wall clock) to a `MarketSession`."""
        moment = now if now is not None else datetime.now(EASTERN)
        if moment.tzinfo is not None:
            moment = moment.astimezone(EASTERN)

        if moment.weekday() >= 5:
            return MarketSession.CLOSED

        wall_clock = moment.time()
        for start, end, session in _SESSION_BOUNDARIES:
            if start <= wall_clock < end:
                return session
        return MarketSession.CLOSED
