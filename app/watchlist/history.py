from collections import defaultdict

from app.core.schemas.watchlist import WatchlistEntry


class WatchlistHistory:
    """In-memory record of every `WatchlistEntry` seen for each symbol, oldest first.

    Lets a caller see how a symbol's score/indicators changed over the course of a
    session (e.g. for display, or a future persistence layer) -- `WatchlistManager`
    records into this on every `refresh()` when one is configured.
    """

    def __init__(self) -> None:
        self._history: dict[str, list[WatchlistEntry]] = defaultdict(list)

    def record(self, entry: WatchlistEntry) -> None:
        """Append `entry` to its symbol's history."""
        self._history[entry.symbol.upper()].append(entry)

    def record_all(self, entries: list[WatchlistEntry]) -> None:
        """Record every entry in `entries`."""
        for entry in entries:
            self.record(entry)

    def for_symbol(self, symbol: str) -> list[WatchlistEntry]:
        """Every recorded entry for `symbol`, oldest first. Empty if none were recorded."""
        return list(self._history.get(symbol.upper(), []))

    def latest(self, symbol: str) -> WatchlistEntry | None:
        """The most recently recorded entry for `symbol`, or `None` if there isn't one."""
        entries = self._history.get(symbol.upper())
        return entries[-1] if entries else None

    def clear(self) -> None:
        """Discard every recorded entry for every symbol."""
        self._history.clear()
