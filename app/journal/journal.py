from pathlib import Path

from app.confidence.models import ConfidenceResult
from app.core.schemas.indicators import IndicatorSnapshot
from app.core.schemas.regime import RegimeType
from app.decision.record import DecisionRecord
from app.journal.statistics import JournalStatistics, compute_statistics
from app.journal.strategy_entry import StrategyJournalEntry
from app.journal.trade import JournalEntry, JournalStatus
from app.strategy.context import StrategyContext
from app.strategy.models import StrategyEvaluation


class TradeJournal:
    """An append-only archive of every `DecisionRecord` produced -- a full history,
    not just latest state. `record()` is the entry point every `DecisionEngine.decide()`
    result should be passed through (the CLI's `scan --with-decision` does this
    automatically -- see `app/main.py`). No broker/order integration or execution of
    any kind; purely a typed record of decisions made.

    `record_strategy_evaluation()` (Sprint 6) is a second, parallel archive: one
    `StrategyJournalEntry` per ranked `StrategyEngine.evaluate()` round, kept
    separate from `JournalEntry` (a different record shape, a different question --
    "what did we decide" vs. "which strategy did we pick and why") rather than
    conflating the two into one persistence mechanism.

    In-memory by default -- construct with `entries=`/`strategy_entries=` to seed it
    (e.g. from `load()`/`load_strategy_entries()`'s result). `save()`/`load()` and
    `save_strategy_entries()`/`load_strategy_entries()` each persist to/from their own
    JSON Lines file so a journal survives a process restart.
    """

    def __init__(
        self,
        entries: list[JournalEntry] | None = None,
        strategy_entries: list[StrategyJournalEntry] | None = None,
    ) -> None:
        self._entries: list[JournalEntry] = list(entries) if entries is not None else []
        self._strategy_entries: list[StrategyJournalEntry] = (
            list(strategy_entries) if strategy_entries is not None else []
        )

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

    def record_strategy_evaluation(
        self, evaluations: list[StrategyEvaluation], context: StrategyContext
    ) -> StrategyJournalEntry:
        """Journal one ranked round of `StrategyEngine.evaluate()` output.

        `evaluations` must already be ranked (`StrategyEngine.evaluate()`'s own
        output, not `StrategyRegistry.evaluate()`'s unranked one) -- `selected_strategy`
        trusts `evaluations[0]` as the winner. An empty `evaluations` (no strategy
        matched `context`'s patterns) journals `selected_strategy=None` with empty
        `rejected_strategies`/`ranking`, not an error.
        """
        ranking = [evaluation.strategy_name for evaluation in evaluations]
        entry = StrategyJournalEntry(
            timestamp=context.timestamp,
            ticker=context.decision.symbol,
            research_profile=context.research_profile.name,
            pattern_matches=context.pattern_matches,
            selected_strategy=ranking[0] if ranking else None,
            rejected_strategies=ranking[1:],
            ranking=ranking,
            reasons=[
                f"[{evaluation.strategy_name}] {reason}"
                for evaluation in evaluations
                for reason in evaluation.reasons
            ],
            warnings=[
                f"[{evaluation.strategy_name}] {warning}"
                for evaluation in evaluations
                for warning in evaluation.warnings
            ],
        )
        self._strategy_entries.append(entry)
        return entry

    def all_entries(self) -> list[JournalEntry]:
        """Every journaled entry, oldest first."""
        return list(self._entries)

    def all_strategy_entries(self) -> list[StrategyJournalEntry]:
        """Every journaled strategy-evaluation round, oldest first."""
        return list(self._strategy_entries)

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

    def save_strategy_entries(self, path: Path | str) -> None:
        """Write every strategy-evaluation entry to `path` as JSON Lines, overwriting
        any existing file."""
        with Path(path).open("w", encoding="utf-8") as journal_file:
            for entry in self._strategy_entries:
                journal_file.write(entry.model_dump_json())
                journal_file.write("\n")

    def load_strategy_entries(self, path: Path | str) -> None:
        """Replace this journal's strategy-evaluation entries with every entry read
        from `path`."""
        loaded: list[StrategyJournalEntry] = []
        with Path(path).open(encoding="utf-8") as journal_file:
            for line in journal_file:
                stripped = line.strip()
                if stripped:
                    loaded.append(StrategyJournalEntry.model_validate_json(stripped))
        self._strategy_entries = loaded
