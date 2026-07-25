# MomentumAI Roadmap

This is MomentumAI's product backlog, organized as sprints. Every coding
session starts by checking the status table below, picking the current (or
next) sprint, and scoping its backlog items with the user before writing
code — rather than making ad hoc, un-scoped changes.

Broker/order integration stays disabled across every sprint until
explicitly revisited.

## Status

| Sprint | Theme | Status |
|---|---|---|
| 1 | Foundation | ✅ Done |
| 2 | Scanner | ✅ Done |
| 3 | Live Watchlist Engine (was "Market Data") | ✅ Done |
| 4 | News | ⬜ Not started |
| 5 | Scoring | ⬜ Not started |
| 6 | Pattern Recognition | ⬜ Not started |
| 7 | Risk Manager | ⬜ Not started |
| 8 | Paper Trading | ⬜ Not started |
| 9 | Dashboard | ⬜ Not started |
| 10 | Backtester | ⬜ Not started |
| 11 | Analytics | ⬜ Not started |
| 12 | AI Trade Coach | ⬜ Not started |

## Pending architectural decisions

Reserved structure exists ahead of the sprint that would implement it, but
these cut across multiple sprints and aren't scheduled to one:

- **`app/engine/`** — a possible unified orchestration layer
  (`scanner_engine.py`, `score_engine.py`, `regime_engine.py`,
  `pattern_engine.py`, `risk_engine.py`) instead of engine classes
  colocated with their domain package. Would touch working code in
  `app/regime/engine.py`, `app/scanner/scoring.py`, and
  `app/scanner/pattern_engine.py` if ever carried out. Not started.
  (`confidence_engine.py` used to be the one real inhabitant, but was
  replaced by `app/confidence/` — see *Confidence Engine* below — so every
  file here is a placeholder again.)
- **`app/patterns/`** — splitting `PatternEngine` into one detector per
  file. See Sprint 6.
- **`app/analytics/`** — see Sprint 11 for where it'd likely be scoped.
  (`app/watchlist/` was in this list too, but graduated to a real
  implementation in Sprint 3; `app/risk/` graduated too, but only
  partially — see *Position Sizing Engine* below and Sprint 7.)
- **Event Bus** — instead of modules calling each other directly, an event
  chain (Scanner Finished → Score Event → Risk Event → Paper Trade Event →
  Analytics Event) that alerting (Discord/email), dashboards, market
  replay, and multiple concurrent strategies could subscribe to without
  each needing to know about the others. No code yet — modules still call
  each other directly. Not scheduled to a sprint.
- **Market Replay** — feed historical intraday data through the pipeline as
  if it were live, to replay a trading day, validate scanner behavior,
  compare strategies under identical conditions, and test changes before
  paper trading. The two preconditions are already true today: every stage
  passes typed models (never dicts), and `MarketDataProvider` is abstract
  (`YahooMarketDataProvider` is the only live implementation) -- a future
  `ReplayMarketDataProvider` implementing that same interface wouldn't
  require changing anything downstream. `TradingDayEngine.get_session()`,
  `WatchlistManager.refresh()`, `ConfidenceEngine.score()`, and
  `QuoteCache` already take an injectable `now`/clock rather than reading
  the wall clock directly, which a replay driver would need to keep the
  whole system's notion of "now" synchronized to the replay position. One
  nuance for whenever this is scoped: `get_price_history()`/
  `get_intraday_bars()`'s `period`/`interval` strings (`"3mo"`, `"1d"`)
  are relative to *now* by convention (a live-API-shaped assumption) -- a
  replay provider would need to resolve "now" as the replay position, not
  the real wall clock. No code yet. Not scheduled to a sprint.

## Confidence Engine

Delivered ahead of its sprint (doesn't map to one of the 12 cleanly —
touches Scoring, Market Regime, and Trading Day Engine at once), and since
reworked (Sprint 4 PR #2, "Build the Confidence Engine") from a score-only
design into an explainable one.

The original `app/engine/confidence_engine.py`'s `ConfidenceEngine`
combined five 0-100 factors (Setup Quality, Market Regime, Strategy Win
Rate, Time of Day, News Quality) via their geometric mean into one number —
no per-factor explanation, just the score. It's been replaced by
`app/confidence/`'s `ConfidenceEngine`: every awarded point is a
`ConfidenceReason` (`{label, points}`), every caution a plain warning
string, and every threshold/points value is config-driven via
`ConfidenceWeights`/`ConfidenceSettings` (`settings.confidence`) — nothing
hardcoded, and nothing "smoothed away" through a hidden blend. It takes a
`MarketSnapshot`, `IndicatorSnapshot`, `ScanResult`, and the new
`StrategyMatch` (`app/core/schemas/strategy.py`) and returns a
`ConfidenceResult` (`score`, `confidence` clamped to `[0, 100]`, a letter
`grade`, `reasons`, `warnings`). Strategy Win Rate is still a
**placeholder** — `StrategyMatch.win_rate` is `None` until Paper
Trading/Backtester (Sprints 8/10) exist. `momentumai scan
--with-confidence` prints the new breakdown. See *Confidence Engine* in the
README for the full reason/warning table.

## Decision Engine

Also delivered ahead of its sprint (Sprint 4 PR #3, "Build the Decision
Engine"), directly on top of the Confidence Engine above. `app/decision/`'s
`DecisionEngine` is the pipeline's final step short of the Trade Planner:
it takes a `ScanResult`, `IndicatorSnapshot`, `StrategyMatch`, and
`ConfidenceResult` and returns one `DecisionRecord` — symbol, matched
strategy name, confidence, a heuristic `market_regime` read, `entry`/
`stop`/`targets` (gated behind price/confidence/regime checks, `None`/empty
rather than a bad plan when a gate fails), and `reasons`/`warnings` carried
forward from the `ConfidenceResult` plus this engine's own. Every threshold
is config-driven via `DecisionSettings` (`settings.decision`) — nothing
hardcoded. `momentumai scan --with-decision` prints it per survivor (can be
combined with `--with-confidence`). No order execution, no broker
integration — a plan idea only, same as `TradePlannerStage`. See *Decision
Engine* in the README for the full gate table.

## Position Sizing Engine

Also delivered ahead of its sprint (Sprint 4 PR #4, "Build the Position
Sizing Engine") — a first, partial slice of Sprint 7 (Risk Manager):
per-trade sizing only, not the portfolio-wide exposure limits/risk rules
Sprint 7 still covers. `app/risk/`'s `PositionSizer.size()` takes a typed
`PositionSizeRequest` (Percent Risk: `account_size` + `risk_pct`, or Fixed
Dollar Risk: `fixed_risk_amount`, directly — plus `entry_price`/
`stop_price` either way) and returns a `PositionSize` (`shares`,
`risk_per_share`, `total_risk`, `position_value`, `warnings`). `RiskSettings`
(`settings.risk`) adds two optional caps, `max_shares`/`max_position_value`
(both uncapped by default) — whichever binds tighter wins, and a warning
says which. Unlike `ConfidenceEngine`/`DecisionEngine`, `app.risk` is a
self-contained leaf package — it never imports `app.config`, so callers
resolve `get_settings().risk` and pass it in explicitly (`Settings.risk`
still re-exports `RiskSettings` for `show-config`/env-var overrides). No
order execution, no broker integration — a sizing suggestion only.
`momentumai size-position --account-size 25000 --entry 5.40 --stop 5.10
--risk-pct 1.0` prints it (833 shares, $249.90 total risk, matching the
worked example this was spec'd from). See *Position Sizing Engine* in the
README for the cap table.

## Trade Journal

The last of the Sprint 4 bonus deliveries ("Sprint 4 - Bonus PR, 'Trade
Journal'") — an early, partial slice of what Sprint 11 (Analytics) would
eventually cover, and closely related to Sprint 8/10 (Paper
Trading/Backtester) once trade outcomes exist to journal. `app/journal/`'s
`TradeJournal` archives every `DecisionRecord` produced: `record()` takes a
`DecisionRecord` plus the `ConfidenceResult`/`IndicatorSnapshot` that
produced it and returns a typed `JournalEntry` (`timestamp`, `ticker`,
`score`, `confidence`, `strategy`, `market_regime`, `entry`, `stop`,
`targets`, `indicators`, `reasons`, `warnings`, `status`). `scan
--with-decision` calls `record()` automatically for every survivor it
decides on (no extra flag) and persists via `save()`/`load()` (JSON Lines,
default `data/journal.jsonl`) so the journal accumulates across runs.
`search()` filters by ticker/status/regime/strategy/min confidence;
`statistics()` aggregates counts/averages into a `JournalStatistics`
(`momentumai journal-stats`). No broker/order integration or execution —
this records *decisions made*, not outcomes; there's no realized P&L to
aggregate until Paper Trading/Backtester exist. See *Trade Journal* in the
README for the full method rundown.

## Housekeeping (pre-Sprint 5)

A full pass over `app/` before Sprint 5 started, checking the codebase
against its own stated conventions rather than adding features:

- **Dead code removed** -- `ConfigurationError`/`RegimeEngineError`
  (`app/core/exceptions.py`) were defined but never raised, caught, or
  imported anywhere; deleted. Every placeholder package (`app/engine/*.py`,
  `app/patterns/`, `app/analytics/`, `app/watchlist/favorites.py`) was
  checked and confirmed to be exactly what the docs already say it is --
  reserved, docstring-only files, not neglected code -- so none of those
  were touched.
- **Docstrings/type hints** -- an AST audit of every public class/function
  in `app/` found 43 methods (mostly `Stage.apply()`/`AlertRule.evaluate()`
  overrides whose behavior wasn't obvious from the base class alone) with
  no docstring; all 43 got one. Type hints were already complete everywhere
  -- zero gaps found.
- **Configuration centralized** -- two gaps found and fixed. `RiskSettings`
  was defined in `app/risk/settings.py` instead of `app/config/settings.py`
  (the single source of truth every other settings namespace follows),
  which also made `app.config` depend on `app.risk` -- backwards, since
  config is meant to be the innermost layer. Moved the class into
  `app/config/settings.py`; `app/risk/settings.py` now just re-exports it,
  so `app.risk` still never imports `app.config` directly (avoiding the
  circular-import trap that caused this shortcut in the first place -- see
  *Position Sizing Engine* above). Separately, `MarketRegimeEngine`'s
  `trend_threshold`/`volatility_threshold` (Sprint 1) were hardcoded
  constructor defaults with no settings wiring at all -- added
  `RegimeSettings` and wired `momentumai classify` to resolve from it.
- **Dependency direction confirmed** -- verified by parsing every
  `import`/`from ... import` in every `app/**/*.py` file (not inferred from
  the docs), not just spot-checked. One real violation found and fixed (the
  `RiskSettings` issue above); no cycles anywhere. One pre-existing,
  intentional layering wart remains and is called out rather than hidden:
  `app.indicators`/`app.watchlist` both reach sideways into
  `app.scanner.indicators.IndicatorEngine` to reuse EMA9/EMA20/ATR instead
  of duplicating it (documented since Sprint 3) -- Sprint 6 (Pattern
  Recognition) is the natural point to revisit it.
- **Dependency graph** -- added to the README (*Architecture* section) as a
  Mermaid diagram, generated from the same parsed edge list, not hand-drawn.

---

## Sprint 1 — Foundation ✅

**Goal:** establish the project skeleton — config, logging, database, and a
first domain engine — following clean architecture, fully typed.

**Delivered:**
- Poetry project; Ruff + Pytest wired into `pyproject.toml`
- Pydantic v2 settings system (`app/config/`), env-var driven
- Loguru logging (`app/core/logger.py`)
- SQLAlchemy 2.x database layer (`app/database/`): engine/session, declarative base, initial `RegimeSnapshot` model
- Market Regime Engine (`app/regime/`): bull/bear/sideways/high-volatility classification from a price series
- Generic Pipeline Engine (`app/core/pipeline.py`): the `Stage`/`Pipeline` abstraction everything since has plugged into
- Typer CLI (`app/main.py`)
- Full unit test coverage

## Sprint 2 — Scanner ✅

**Goal:** a real momentum scanner built as a chain of modular, typed
pipeline stages instead of one big `scan()` function.

**Delivered:**
- `app/providers/`: abstract interfaces (`interfaces/`) separate from concrete implementations (`implementations/`) for market data, news, float data, calendar. `YahooMarketDataProvider` is the one live implementation; news/float/calendar are `Null*Provider` stubs (no data source chosen yet)
- Scanner pipeline (`app/scanner/`): Market Data → Universe Builder → Price → Gap → RVOL → Float → Market Cap → News → Scoring → Indicator Engine → Pattern Engine
- `ScoringEngine`: weighted 0–100 composite score
- `IndicatorEngine`: EMA9, EMA20, ATR
- `PatternEngine`: New High, Higher-Highs/Higher-Lows, Range Breakout, Bull Flag
- Trade Planner (`app/planner/`): entry/stop/target/size `Trade` plans from scored candidates (still no broker integration)
- Trading Day Engine (`app/core/trading_day.py`): market session clock + `Strategy.can_trade()` interface (`app/strategy/`)
- `ScannerSettings`: every threshold/weight config-driven, nothing hardcoded
- Typed models: `ScanCandidate`, `ScanResult`, `PriceBar`/`IntradayBar`, `StockQuote`, `MarketSnapshot`, `NewsItem`, `Trade`
- Full unit test coverage

## Sprint 3 — Live Watchlist Engine ✅

**Retargeted.** Originally reserved for "Market Data" (see the roadmap
history for that placeholder text); redefined to a live watchlist engine
instead when the sprint was actually scoped. `app/providers/market_data.py`
/ `StockQuote` / `MarketSnapshot` extensions (a second `MarketDataProvider`
implementation, a live snapshot source) remain unscoped for a future
sprint — `polygon.py`/`finnhub.py` are still just reserved placeholders in
`app/providers/implementations/`.

**Goal:** track scanner survivors live through the day — quote cache,
reused indicator engine, explainable scoring, and an alert framework —
with the data provider kept abstract so no broker integration was needed.

**Delivered:**
- `QuoteCache` (`app/watchlist/quote_cache.py`): thread-safe (single lock),
  TTL-cached `StockQuote` per symbol via `get_quote()` (derived from the
  latest intraday or daily bar — no new `MarketDataProvider` method
  needed), plus a lower-level `update()`/`get()`/`all_quotes()` interface
  for direct/provider-agnostic access
- `WatchlistScorer` (`app/watchlist/scoring.py`): explainable score — every
  point comes with a `ScoreReason` (`{label, points}`), not a black-box
  number; weights are config-driven via `ScannerSettings`
  (`watchlist_above_ema9_points` etc.), not hardcoded
- `rank_candidates()` (`app/watchlist/candidate.py`): sorts entries by
  score, highest first — `WatchlistManager.refresh()` always returns
  ranked entries
- `WatchlistHistory` (`app/watchlist/history.py`): in-memory per-symbol
  record of every entry seen over time, oldest first
- `AlertRule`/`AlertEngine` (`app/watchlist/alerts.py`): rule-based
  evaluation framework (`ScoreThresholdRule`, `BullishAlignmentRule`,
  `TradableWindowRule`) whose `Alert`s carry the firing entry's own
  `reasons` — summarizing *why* a stock became a candidate, not just that
  it did. Delivery (Discord/email/dashboard) is separate, not built (see
  Event Bus above)
- `WatchlistManager`/`build_watchlist_manager()` (`app/watchlist/manager.py`):
  orchestrates the above, reusing the scanner's own `IndicatorEngine`
  rather than duplicating EMA/ATR logic, and optionally reusing
  `Strategy`/`TradingDayEngine` for a `can_trade` field per entry;
  `build_watchlist_manager()` resolves `WatchlistScorer`'s weights from
  config, matching `build_scan_stages()`'s pattern
- `app/indicators/`: `compute_opening_range()`/`is_opening_range_breakout()`/
  `is_opening_range_breakdown()` and `compute_support_resistance()` are
  genuinely new; VWAP/RVOL were extracted (behavior-preserving) from
  `MarketDataStage`/`RVOLFilter` into reusable functions
  (`app/core/indicator_math.py`) rather than duplicated. `IndicatorEngine`
  (`app/indicators/engine.py`, distinct from the scanner's own of the same
  name) composes EMA9/EMA20/ATR/VWAP/RVOL/Opening-Range/Support-Resistance
  into one typed `IndicatorSnapshot`
- Typed models, not dicts: `WatchlistEntry`, `WatchlistIndicators`,
  `ScoreReason`, `Alert` (`app/core/schemas/watchlist.py`),
  `IndicatorSnapshot`, `OpeningRange`, `SupportResistance`
  (`app/core/schemas/indicators.py`)
- Structured logging (Loguru) added to `QuoteCache`, `WatchlistManager`, `AlertEngine`
- `momentumai watchlist --symbols ... --score-threshold ... --with-indicators` CLI command
- Full unit test coverage, including concurrency tests for `QuoteCache`'s
  thread safety; `favorites.py` remains the one placeholder left in
  `app/watchlist/` (favoriting wasn't part of this sprint)

## Sprint 4 — News

*Scope not yet defined.* Likely replaces
`app/providers/implementations/null_news.py`'s `NullNewsProvider` with a
real implementation of `app/providers/interfaces/news.py`'s `NewsProvider`,
building on the existing `NewsItem` model and the catalyst-keyword tagging
already in `NewsFilter`.

## Sprint 5 — Scoring

*Scope not yet defined.* Likely refines/tunes `ScoringEngine`
(`app/scanner/scoring.py`) beyond the current v1 weighted-point heuristic.

## Sprint 6 — Pattern Recognition

*Scope not yet defined.* Plan is to split the single `PatternEngine`
(`app/scanner/pattern_engine.py`, still the live one today) into
`app/patterns/` — one independently testable detector per file:
`bull_flag.py` (migrated from the existing working detector), plus four new
patterns to design: `orb.py` (note: Opening Range *detection* already
exists as `app.indicators.opening_range`, delivered in Sprint 3 — this
file would be the breakout *pattern* built on top of it, if still wanted
as a distinct concept), `vwap_bounce.py`, `flat_top.py`, `pullback.py`,
`gap_go.py`. What happens to today's `NEW_HIGH` and
`HIGHER_HIGHS_HIGHER_LOWS` detectors (not in the new file list) is still
undecided. Support/Resistance level detection was delivered early, in
Sprint 3 (`app.indicators.support_resistance`) — not needed here anymore.

## Sprint 7 — Risk Manager

Per-trade position sizing was delivered early — see *Position Sizing
Engine* above (`app/risk/position_sizer.py`). What's left, scope still not
yet defined: exposure limits and risk rules *across* the portfolio (e.g.
max concurrent positions, max total exposure, correlated-risk checks) —
`app/engine/risk_engine.py` remains a placeholder for that.

## Sprint 8 — Paper Trading

*Scope not yet defined.* Maps to the existing `app/paper/` placeholder
package. Still not broker/live-order integration.

## Sprint 9 — Dashboard

*Scope not yet defined.* Maps to the existing `app/dashboard/` placeholder
package.

## Sprint 10 — Backtester

*Scope not yet defined.* No placeholder package exists yet.

## Sprint 11 — Analytics

*Scope not yet defined.* Maps to the existing `app/analytics/` placeholder
package (`performance.py`, `statistics.py`, `expectancy.py`,
`equity_curve.py`, `sharpe.py`, `drawdown.py`), deliberately kept separate
from paper trading execution (Sprint 8).

## Sprint 12 — AI Trade Coach

*Scope not yet defined.* No placeholder package exists yet.
