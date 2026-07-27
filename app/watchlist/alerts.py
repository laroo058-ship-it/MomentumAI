from abc import ABC, abstractmethod
from datetime import UTC, datetime

from app.core.logger import logger
from app.core.schemas.watchlist import Alert, WatchlistEntry


class AlertRule(ABC):
    """A single condition that can fire an `Alert` for a `WatchlistEntry`.

    A framework, not delivery: rules decide *whether* and *why* to alert;
    sending that alert somewhere (Discord, email, a dashboard) is a separate,
    not-yet-built concern (see the Event Bus note in docs/ROADMAP.md).
    """

    name: str

    @abstractmethod
    def evaluate(self, entry: WatchlistEntry) -> bool:
        """Return True if this rule fires for `entry`."""

    @abstractmethod
    def message(self, entry: WatchlistEntry) -> str:
        """Return the human-readable message for a firing of this rule."""


class ScoreThresholdRule(AlertRule):
    """Fires when an entry's score is at or above `threshold`."""

    name = "score_threshold"

    def __init__(self, *, threshold: float = 70.0) -> None:
        self._threshold = threshold

    def evaluate(self, entry: WatchlistEntry) -> bool:
        """True if `entry.score` is at or above `threshold`."""
        return entry.score >= self._threshold

    def message(self, entry: WatchlistEntry) -> str:
        """Describe the firing threshold crossing."""
        return f"{entry.symbol} score {entry.score:.1f} >= {self._threshold:.1f}"


class BullishAlignmentRule(AlertRule):
    """Fires when price is above both EMA9 and EMA20, and EMA9 is above EMA20."""

    name = "bullish_alignment"

    def evaluate(self, entry: WatchlistEntry) -> bool:
        """True if price is above EMA9, which is above EMA20."""
        ema9, ema20 = entry.indicators.ema9, entry.indicators.ema20
        if ema9 is None or ema20 is None:
            return False
        return entry.quote.price > ema9 > ema20

    def message(self, entry: WatchlistEntry) -> str:
        """Describe the bullish alignment."""
        return f"{entry.symbol} price is above both EMA9 and EMA20 (bullish alignment)"


class TradableWindowRule(AlertRule):
    """Fires when the `WatchlistManager`'s configured `Strategy` now allows trading."""

    name = "tradable_window"

    def evaluate(self, entry: WatchlistEntry) -> bool:
        """True if `entry.can_trade` is `True`."""
        return entry.can_trade is True

    def message(self, entry: WatchlistEntry) -> str:
        """Describe the tradable window."""
        return f"{entry.symbol} is now inside a tradable session window"


class AlertEngine:
    """Evaluates a set of `AlertRule`s against watchlist entries."""

    def __init__(self, rules: list[AlertRule]) -> None:
        self._rules = rules

    def evaluate(
        self, entries: list[WatchlistEntry], *, now: datetime | None = None
    ) -> list[Alert]:
        """Run every configured rule against every entry, returning all fired `Alert`s."""
        timestamp = now or datetime.now(UTC)
        alerts = []
        for entry in entries:
            for rule in self._rules:
                if rule.evaluate(entry):
                    alerts.append(
                        Alert(
                            symbol=entry.symbol,
                            rule_name=rule.name,
                            message=rule.message(entry),
                            reasons=entry.reasons,
                            triggered_at=timestamp,
                        )
                    )
        if alerts:
            logger.info("{} alert(s) fired", len(alerts))
        return alerts
