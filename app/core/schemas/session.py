from enum import StrEnum


class MarketSession(StrEnum):
    """A slice of the US equities trading day, each with its own trading character.

    Boundaries are in US/Eastern time. Outside 4:00-16:00 on a weekday, or on a
    weekend, the session is `CLOSED`.
    """

    EARLY_PREMARKET = "early_premarket"
    MAIN_PREMARKET = "main_premarket"
    OPENING_DRIVE = "opening_drive"
    MOMENTUM_WINDOW = "momentum_window"
    LUNCH = "lunch"
    AFTERNOON = "afternoon"
    POWER_HOUR = "power_hour"
    CLOSED = "closed"
