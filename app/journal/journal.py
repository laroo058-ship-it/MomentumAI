from pathlib import Path

from app.confidence.models import ConfidenceResult
from app.core.schemas.indicators import IndicatorSnapshot
from app.core.schemas.regime import RegimeType
from app.decision.record import DecisionRecord
from app.journal.statistics import JournalStatistics, compute_statistics
from app.journal.trade import JournalEntry, JournalStatus


class TradeJournal:
    """An append-only archive of every `DecisionRecord` produced -- a full history,
    not just latest state. `record()` is the entry point every `DecisionEngine.decide()`
    result should be passed through (the CLI's `scan --with-decision` does this
    automatically -- see `app/main.py`). No broker/order integration or execution of
    any kind; purely a typed record of decisions made.

    In-memory by default -- construct with `entries=` to seed it (e.g. from `load()`'s
    result). `save()`/`load()` persist to/from a JSON Lines file (one `JournalEntry`
    per line) so a journal survives a process restart.
    """

    def __init__(self, entries: list[JournalEntry] | None = None) -> None:
        self._entries: list[JournalEntry] = list(entries) if entries is not None else []

    def record(
        self,
        decision: DecisionRecord,
        confidence: ConfidenceResult,
        indicators: IndicatorSnapshot,
    ) -> JournalEntry:
        """Journal one `DecisionRecord`, alongside the `ConfidenceResult`/
        `IndicatorSnapshot` that produced it -- `score`/`indicators` context
        `DecisionRecord` alone doesn't carry."""
        status = JournalStatus.PLANNED if decision.entry is not None else JournalStatus.NO_TRADE
        entry = JournalEntry(
            timestamp=decision.timestamp,
            ticker=decision.symbol,
            score=confidence.score,
            confidence=decision.confidence,
            strategy=decision.strategy,
            market_regime=decision.market_regime,
            entry=decision.entry,
            stop=decision.stop,
            targets=decision.targets,
            indicators=indicators,
            reasons=decision.reasons,
            warnings=decision.warnings,
            status=status,
        )
        self._entries.append(entry)
        return entry

    def all_entries(self) -> list[JournalEntry]:
        """Every journaled entry, oldest first."""
        return list(self._entries)

    def search(
        self,
        *,
        ticker: str | None = None,
        status: JournalStatus | None = None,
        market_regime: RegimeType | None = None,
        strategy: str | None = None,
        min_confidence: float | None = None,
    ) -> list[JournalEntry]:
        """Every journaled entry matching all of the given filters (unset ones are
        ignored), oldest first."""
        results = self._entries
        if ticker is not None:
            results = [e for e in results if e.ticker == ticker]
        if status is not None:
            results = [e for e in results if e.status is status]
        if market_regime is not None:
            results = [e for e in results if e.market_regime is market_regime]
        if strategy is not None:
            results = [e for e in results if e.strategy == strategy]
        if min_confidence is not None:
            results = [e for e in results if e.confidence >= min_confidence]
        return list(results)

    def statistics(self) -> JournalStatistics:
        """Aggregate stats over every journaled entry -- see `JournalStatistics`."""
        return compute_statistics(self._entries)

    def save(self, path: Path | str) -> None:
        """Write every entry to `path` as JSON Lines, overwriting any existing file."""
        with Path(path).open("w", encoding="utf-8") as journal_file:
            for entry in self._entries:
                journal_file.write(entry.model_dump_json())
                journal_file.write("\n")

    def load(self, path: Path | str) -> None:
        """Replace this journal's entries with every entry read from `path`."""
        loaded: list[JournalEntry] = []
        with Path(path).open(encoding="utf-8") as journal_file:
            for line in journal_file:
                stripped = line.strip()
                if stripped:
                    loaded.append(JournalEntry.model_validate_json(stripped))
        self._entries = loaded
