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
- **`app/analytics/`** — see Sprint 11 for where it'd likely be scoped.
  (`app/watchlist/` was in this list too, but graduated to a real
  implementation in Sprint 3; `app/risk/` graduated too, but only
  partially — see *Position Sizing Engine* below and Sprint 7; `app/patterns/`
  graduated too — splitting `PatternEngine` into one detector per file was
  the plan here, and Sprint 5 delivered a plugin architecture with 8
  detectors, independent of `app.scanner.pattern_engine.PatternEngine` — see
  *Pattern Engine* below and Sprint 6.)
- **Event Bus** — instead of modules calling each other directly, an event
  chain (Scanner Finished → Score Event → Risk Event → Paper Trade Event →
  Analytics Event) that alerting (Discord/email), dashboards, market
  replay, and multiple concurrent strategies could subscribe to without
  each needing to know about the others. No code yet — modules still call
  each other directly. Not scheduled to a sprint.
- **Decision Pipeline reordering: Strategy Engine before Decision Engine**
  (raised by the user right after the Strategy Evaluation Engine landed —
  see *Strategy Evaluation Engine* above). Target shape:
  `Scanner → Pattern Engine → Confidence Engine → Strategy Engine →
  Decision Engine → Trade Planner → Journal` — the inverse of what Sprint 6
  actually built (`Decision Engine → Strategy Engine`, justified at the time
  by `StrategyContext` needing a `DecisionRecord` as input). This is a real
  inversion, not a relabeling: `DecisionEngine` would need to consume a
  `StrategyEvaluation` (or the winning strategy) instead of the reverse, and
  its role would shift from "compute entry/stop/targets via one generic
  formula" to "gate/approve a strategy-produced plan" — meaningful because
  today every strategy shares `DecisionEngine`'s one `stop_pct`/
  `reward_multiples` formula regardless of which pattern it's built around,
  and a Bull Flag's natural stop (below the flag) arguably shouldn't be
  computed the same way a VWAP Bounce's is (below VWAP). Carrying this out
  would also require rethinking `TradePlanner`'s role alongside
  `DecisionEngine`'s (right now `TradePlanner` deliberately never recomputes
  what `DecisionEngine` decided — that boundary needs to be re-derived, not
  just moved, once `DecisionEngine` itself gates rather than computes).
  Explicitly deferred rather than acted on immediately — Sprint 6's
  Decision→Strategy code is built, tested, and documented against the
  current order; this note exists so the intent isn't lost before whichever
  future sprint takes it on. Not scheduled to a sprint.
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

## Sprint 5 — Research Engine Foundation

The first sprint framed explicitly as quantitative research rather than
infrastructure. Freezes Core as of this point (`docs/CORE_SPEC.md` is the
new architectural contract -- package responsibilities, dependency rules,
the Decision Pipeline, replay/configuration/testing philosophy) and adds
three new packages on top of it, all leaves or near-leaves in the
dependency graph (see `docs/CORE_SPEC.md`'s *Dependency Rules*):

- **`app/patterns/`** -- a plugin architecture for chart-pattern detection.
  `PatternEngine` evaluates whatever's registered in a `PatternRegistry`
  against a `PatternContext`; adding a pattern means registering a new
  `PatternDetector`, never touching the engine. Ships with 8 initial
  detectors (Bull Flag, Opening Range Breakout, VWAP Bounce, Gap and Go,
  EMA Pullback, High Tight Flag, Flat Top Breakout, ABCD), each a
  documented v1 heuristic, not a tuned/backtested rule. Independent of
  `app.scanner.pattern_engine.PatternEngine` by design -- depends only on
  `app.core`, not `app.scanner`, deliberately avoiding the
  `app.indicators`/`app.watchlist` → `app.scanner` layering wart the
  housekeeping pass flagged above. Effectively delivers Sprint 6's
  originally-planned "one detector per file" split, just as a new plugin
  architecture rather than a migration of the scanner's existing detectors
  -- see Sprint 6 below.
- **`app/trade_planner/`** -- `TradePlanner` synthesizes a `DecisionRecord`
  with `PatternMatch`/`ConfidenceResult`/`RiskSettings` context into one
  final `TradePlan` (`suggested_entry`/`stop`/`target_1`/`target_2`/
  `expected_r`/`confidence`/`rationale`). Doesn't recompute anything
  `DecisionEngine` already did -- reads its entry/stop/targets directly.
- **`app/research/`** -- `FeatureAttribution` (structured "why" a symbol
  scored the way it did, across 8 named features, each with a real
  `contribution` where `ConfidenceEngine`/`PatternEngine` already scores it
  and an informational one where it doesn't yet) and `FeatureVector` (the
  market state behind one decision, as a typed research-dataset snapshot --
  explicitly not training data).

No broker integration, no live trading, no order execution, no backtesting,
no machine learning -- see *Project Goals* in `docs/CORE_SPEC.md`. See
*Pattern Engine*, *Trade Planner*, and *Feature Attribution & Feature
Vectors* in the README for full detail and usage examples.

### Engineering Review

The first sprint to close with this section -- see *Engineering Review* in
`CONTRIBUTING.md` for the convention itself, adopted starting this sprint.

**Architectural decisions:**
- `app.patterns` was built as a brand-new, independent engine rather than a
  migration of `app.scanner.pattern_engine.PatternEngine` -- and given zero
  dependency on `app.scanner`, deliberately, so it couldn't extend the
  `app.indicators`/`app.watchlist` → `app.scanner` layering wart the
  previous housekeeping pass had just flagged.
- `PatternContext.indicators` takes a pre-computed `IndicatorSnapshot`
  rather than raw bars, so detectors read `.vwap`/`.opening_range`/etc.
  instead of recomputing them -- pushing "who computes indicators" entirely
  outside this package rather than half-solving it inside.
- `FeatureAttribution` was designed to report `contribution=0.0` with an
  informational explanation for features `ConfidenceEngine` doesn't
  actually score (EMA Alignment, Market Regime, News), rather than inventing
  a plausible-looking number -- chosen over quietly extending
  `ConfidenceEngine`'s own scoring, which `docs/CORE_SPEC.md`'s "freeze the
  core" framing rules out for this sprint.
- `TradePlan.expected_r`/`FeatureVector.shares_float` renamed the spec's
  `expected_R`/`float` to match this codebase's snake_case, builtin-avoiding
  convention rather than matching the literal field names given.

**Tradeoffs accepted:**
- Two pattern engines now exist with no reconciliation plan (a real
  fork, not a superficial one) in exchange for shipping the new one without
  risking the scanner's live, tested behavior mid-sprint.
- `app.patterns`/`app.trade_planner`/`app.research` aren't wired into
  `app.main`/`app.pipeline` yet -- correct per this sprint's "architecture,
  not integration" scope, but it means none of this is reachable from the
  CLI today, only from direct Python calls (as exercised in tests).
- The 8 detectors' thresholds (e.g. High Tight Flag's 100% pole gain, ABCD's
  38.2-78.6% retracement zone) are defensible starting points, not
  validated ones -- chosen for architectural completeness over spending the
  sprint tuning any single one.

**Technical debt:**
- No CLI wiring for any of the three new packages (see *Recommendations*
  in the sprint's final deliverable).
- The pattern-engine duplication above, unresolved.
- The pre-existing `app.indicators`/`app.watchlist` → `app.scanner`
  dependency, still unresolved (Sprint 5 avoided adding to it, didn't fix
  it).
- `ABCD`'s swing-point detection (fixed three-way window split) is the
  crudest of the eight detectors and the most likely to need a real
  pivot-detection algorithm before it's usable for anything beyond
  demonstrating the architecture.

**Assumptions introduced:**
- `PatternContext.intraday_bars`/`.indicators` will be populated by
  whatever eventually wires this engine into the live pipeline -- no code
  path does this yet, so it's untested against real intraday data shapes,
  only synthetic test fixtures.
- `FeatureVector` is described as "not training data," but its actual
  suitability for any specific downstream research use (the reason it
  exists) hasn't been validated against a real research workflow -- only
  that it's typed and captures the intended fields.
- `TradePlanner`'s choice of `target_2`'s reward multiple as `expected_r`
  (falling back to `target_1` if only one target exists) assumes a
  two-target plan is the common case; untested against `DecisionSettings`
  configurations with more or fewer `reward_multiples`.

**What should be validated before the next sprint:**
- Decide the two-pattern-engine question (migrate, keep both, or retire
  one) before building anything else on top of either.
- Confirm `PatternContext` construction against a real `IndicatorEngine` +
  live bars, not just synthetic fixtures, before wiring `app.patterns` into
  the CLI/pipeline.
- Spot-check `TradePlan.expected_r` against a `DecisionSettings` with
  `reward_multiples` of length other than 2 (e.g. `[1.0]` or
  `[1.0, 2.0, 3.0, 4.0]`) to confirm the fallback behaves as intended.
- Re-run the housekeeping sprint's dependency-graph/docstring/dead-code
  scripts after any CLI wiring lands, the same way this sprint did before
  considering itself done.

## Research Profiles

A direct follow-on to Sprint 5, proposed as "the one architectural
recommendation" worth adding before further feature work: named, swappable
bundles of `ScannerSettings` overrides (`app.config.profiles`) for
re-running the same deterministic pipeline under a different research
hypothesis. Ships with `default` (no-op, always exists), four compound
"hypothesis" profiles (`aggressive`, `conservative`, `small_cap`,
`large_cap`), and four single/dual-variable "named experiment" profiles
(`gap20_rvol5`, `gap30_rvol8`, `float10m`, `float20m`, added the same day
on review -- the mechanism already supported arbitrary names, this just
demonstrates it) — all in `app/config/research_profiles.yaml`, hand-editable
without touching Python. Profile naming is entirely free-form; both styles
are the exact same `ResearchProfile` mechanism. `momentumai scan --profile
aggressive` / `momentumai research-profiles` (list available). See
*Research Profiles* in the README, `docs/CORE_SPEC.md`'s Configuration
Philosophy section, and the new `docs/ARCHITECTURE.md` (added this round,
alongside `CORE_SPEC.md`, as the data-flow companion to its contract view)
for the full design.

The one property this was designed around from the start: profile
resolution happens entirely *before* the scanner pipeline is constructed —
`PatternEngine`, every `PatternDetector`, `ScoringEngine`, and every scanner
stage receive an ordinary, already-resolved `ScannerSettings` and have no
notion that a "profile" concept exists. Explicitly framed as research
configuration, not trading-style recommendation — see the module docstring
in `app/config/profiles.py`.

### Engineering Review

**Architectural decisions:**
- Research Profiles are a **second configuration mechanism**, deliberately
  distinct from the env-var-driven `Settings` singleton `docs/CORE_SPEC.md`
  otherwise describes as the one source of truth — because profiles need to
  be selectable *at runtime* (`--profile aggressive`), not fixed per-process
  the way `MOMENTUMAI_*` env vars are. `CORE_SPEC.md`'s Configuration
  Philosophy section was updated explicitly to describe this, per its own
  amendment rule, rather than letting the two mechanisms coexist
  undocumented.
- `ResearchProfile` lives in `app/config/profiles.py` (inside `app.config`,
  not a new top-level package) specifically so it can reference
  `ScannerSettings` directly without creating a new `app.*` → `app.config`
  edge from outside the config layer -- `app.config` itself still has zero
  dependencies on any other top-level package.
- Profile resolution was placed *before* pipeline/engine construction, not
  threaded through as a parameter to `PatternEngine`/`DecisionEngine`/etc.
  -- the deciding factor was keeping every existing engine's public API and
  determinism guarantees completely unchanged (see Replay Philosophy).
- `ResearchProfileRegistry` mirrors `app.patterns.PatternRegistry`'s exact
  method names (`register`/`unregister`/`get`/`all`) rather than inventing
  a new registry shape, on the reasoning that this codebase should have one
  registry pattern, not two.

**Tradeoffs accepted:**
- YAML profile definitions (via PyYAML, a new dependency) over a
  Python-only registry, even though "Python-defined, typed" was the chosen
  answer for the *model/registry* -- the profile *values* needed to be
  editable without a code change for the feature to deliver on "parameter
  tuning and experimentation" as a non-developer-facing activity.
- The `--profile` CLI flag only affects `scan` (the one command where
  `ScannerSettings` governs) -- `app.patterns`/`app.trade_planner` aren't
  reachable from the CLI at all yet (a Sprint 5 gap this doesn't close),
  so there was nothing further to wire a profile into.
- Individual `--min-price`/etc. flags still win over a `--profile`'s
  values when both are given, rather than making them mutually exclusive --
  chosen for flexibility (surgical override on top of a named hypothesis)
  at the cost of a slightly less obvious precedence rule to document.

**Technical debt:**
- `ResearchProfile` only covers `ScannerSettings` fields today -- Pattern/
  Confidence/Decision threshold overrides (which the original proposal's
  prose implied, even though its worked example didn't) are not
  implemented. Extending it is additive (a new sub-model + one more
  resolve call per `docs/CORE_SPEC.md`'s design), not a redesign, but it
  doesn't exist yet.
- No validation that a profile's overrides are internally sensible (e.g.
  nothing stops a profile from setting `price_min > price_max`) -- it's
  exactly as permissive as constructing a `ScannerSettings` by hand already
  was, just now reachable by name.

**Assumptions introduced:**
- That researchers primarily want to vary the scanner's *universe* filter
  (gap/RVOL/float/price) rather than detector-level or confidence-level
  thresholds -- taken directly from the worked example given, not
  independently validated against a real research workflow.
- That a YAML-defined profile named `default` should silently replace the
  built-in one (rather than being rejected as a reserved name) -- untested
  against whether that's actually the least-surprising behavior for
  someone editing the YAML file by hand.

**What should be validated before the next sprint:**
- Try `--profile` against a real (not fake-ticker) scan to confirm the
  aggressive/conservative thresholds produce sensibly different survivor
  counts on live data, not just the synthetic CLI test fixture.
- Decide whether Pattern/Confidence/Decision overrides are actually wanted
  before adding them speculatively.
- Revisit once Market Replay (still unbuilt) exists: confirm a replay
  driver can select a profile the same way a live `scan` does, per this
  feature's stated motivation.

## Pattern Subsystem Consolidation

Resolves the open question the Sprint 5 Engineering Review flagged as
technical debt: "decide the two-pattern-engine question (migrate, keep
both, or retire one)." **Answer: migrate.** `app.patterns` is now the
**single** pattern-detection implementation in the codebase — the original
`app.scanner.pattern_engine.PatternEngine` (New High, Higher-Highs/
Higher-Lows, Range Breakout, Bull Flag, hardcoded as private methods on one
monolithic `Stage`) has been retired; its logic was ported into three new
`PatternDetector`s (`NewHighDetector`, `HigherHighsHigherLowsDetector`,
`RangeBreakoutDetector` — `bull_flag` already existed in `app.patterns`, so
only needed one copy). `app.patterns` now ships 11 detectors total.

`app.scanner.pattern_engine.PatternTaggingStage` (the renamed `Stage`) is
now a thin adapter: it builds a `PatternContext` from `candidate.bars`,
evaluates a 4-detector registry (the ones with a `PatternType` equivalent),
and translates `PatternMatch.pattern_name` back into `PatternType` for
`ScanCandidate.patterns` — exactly the same output contract `ScoringEngine`
and every existing test already depended on. All 8 of the original
scanner-pattern tests (renamed to `test_scanner_pattern_tagging_stage.py`)
pass unmodified in substance, confirming byte-for-byte behavioral parity.

Pattern thresholds that used to live in `ScannerSettings` (`pattern_high_lookback`,
`pattern_range_lookback`, `pattern_pole_bars`, `pattern_flag_bars`,
`pattern_min_pole_gain_pct`, `pattern_max_flag_range_pct`) moved to
`PatternSettings` (`new_high_lookback`, `higher_highs_higher_lows_window` —
newly configurable; it was a hardcoded `3` before — `range_breakout_lookback`,
plus the existing `bull_flag_*` fields) — one settings surface for every
pattern threshold, whether scanner-facing or research-only. See *Pattern
Engine* in the README and the Package Responsibilities/Dependency Rules
sections of `docs/CORE_SPEC.md` (updated alongside `docs/ARCHITECTURE.md`
this round) for the full design.

### Engineering Review

**Architectural decisions:**
- `app.patterns` remains a leaf (`app.core`/`app.config` only) even though
  `app.scanner` now depends on it — the adapter (`PatternTaggingStage`)
  lives entirely on the scanner side of that boundary. This was the
  deciding constraint on every other choice in this round: preserve the
  leaf property rather than let the "consolidate two engines" goal justify
  a shortcut through it.
- Kept `PatternTaggingStage`'s constructor as flat kwargs
  (`high_lookback`, `pole_bars`, etc.) mirroring every other `Stage` in
  `app.scanner`, rather than accepting a `PatternRegistry`/`PatternSettings`
  directly -- internally it still builds a real `PatternRegistry` of real
  `app.patterns` detectors, so this is a convenience constructor over the
  canonical mechanism, not a parallel one.
- Renamed the scanner's `PatternEngine` to `PatternTaggingStage` rather
  than keeping the name -- "consolidate to a single `PatternEngine`" was
  read literally: exactly one class with that name should exist codebase-wide.
- Did not extend `PatternType`/`ScanCandidate.patterns` to cover the other 7
  detectors (ORB, VWAP Bounce, Gap and Go, EMA Pullback, High Tight Flag,
  Flat Top Breakout, ABCD) -- reconciliation was scoped as distinct from
  expansion, per the task's own framing ("before expanding the Pattern
  Engine, reconcile...").

**Tradeoffs accepted:**
- `PatternTaggingStage` constructs its own small 4-detector `PatternRegistry`
  per instantiation rather than reusing `build_pattern_registry()`'s full
  11-detector one and filtering -- more code (a second detector-list), but
  avoids evaluating 7 detectors whose data requirements (`indicators`,
  `intraday_bars`) this Stage never populates, every single scan.
- `NewHighDetector`/`RangeBreakoutDetector`/`HigherHighsHigherLowsDetector`
  use a flat placeholder `confidence` (60.0) rather than a computed score,
  matching the original implementation's boolean-only nature -- `RangeBreakoutDetector`
  is the one exception (`confidence` scales with breakout %), since that
  computation was free to add and strictly more informative than the
  original bare boolean.
- `PatternContext.timestamp` inside `PatternTaggingStage` reads the wall
  clock (`datetime.now(UTC)`) rather than threading a clock through
  `Stage.apply()`'s fixed signature -- accepted because the value is
  discarded immediately (only `pattern_name` is read back), so it never
  affects this Stage's actual output or replay-compatibility, but it's a
  minor asymmetry against this codebase's usual "no engine reads the wall
  clock" discipline worth naming rather than glossing over.

**Technical debt:**
- `ScanCandidate.patterns`/`PatternType` still only cover 4 of 11 patterns
  -- the other 7 remain reachable only through direct `app.patterns` calls,
  not the scanner pipeline or its CLI output. Extending this is additive
  (new `PatternType` values + registering more detectors in
  `PatternTaggingStage`), not a redesign, but doesn't exist yet.
- The pre-existing `app.indicators`/`app.watchlist` → `app.scanner` layering
  exception is still unresolved -- this round deliberately didn't extend it
  further, but also didn't fix it, same status as last round.
- No detector in the 11-strong library has been tuned or backtested against
  real historical data -- three more (the ported ones) exist now, same
  caveat as the original 8.

**Assumptions introduced:**
- That `higher_highs_higher_lows_window=3` (newly configurable, previously
  a hardcoded constant) is a reasonable default rather than a specific
  value someone actually wants to tune -- inherited from the original's
  hardcoded value, not independently chosen.
- That "the four detectors with a `PatternType` equivalent" is the right
  boundary for what the scanner pipeline surfaces, rather than (for
  example) all 11 filtered by data availability at runtime -- a design
  choice made for simplicity, not validated against what a researcher
  actually wants visible in `ScanCandidate.patterns`.

**What should be validated before beginning historical validation and
backtesting:**
- Run the full scanner pipeline against real (not fake-ticker) historical
  data and confirm `ScanCandidate.patterns` output is identical before vs.
  after this consolidation for a representative symbol set -- the unit
  tests confirm logical parity on synthetic bars; this would confirm it
  end-to-end.
- Decide, before backtesting begins, whether the other 7 detectors should
  be extended into `ScanCandidate.patterns`/`PatternType` -- backtesting
  will want to evaluate all 11 patterns' predictive value, not just 4, and
  that decision shapes how backtesting data gets assembled.
- Confirm `PatternSettings`' new fields' defaults
  (`new_high_lookback=20`, `higher_highs_higher_lows_window=3`,
  `range_breakout_lookback=10`) against historical data before treating
  them as anything more than "whatever the original hardcoded values were."
- Re-run the housekeeping sprint's dependency-graph/docstring/dead-code
  scripts once more after any further pattern-subsystem work, the same way
  this round did before considering itself done.

## Strategy Evaluation Engine

Scoped by the user as "Sprint 6 — Strategy Evaluation Engine," titled
descriptively here instead (matching *Research Profiles*/*Pattern Subsystem
Consolidation* above) to avoid colliding with the pre-existing `## Sprint 6
— Pattern Recognition` entry in the original numbered plan further down this
document — that entry describes a different, already-resolved question (see
*Pattern Subsystem Consolidation* above) and was left as-is rather than
renumbered.

Adds `StrategyEngine` (`app.strategy.engine`): a plugin architecture that
ranks which of five known trade-setup archetypes
(`GapAndGoStrategy`/`BullFlagStrategy`/`VwapBounceStrategy`/`OrbStrategy`/
`EmaPullbackStrategy`) best fits a symbol's current `DecisionRecord` +
`PatternMatch`es + `ConfidenceResult` + `RegimeType` + `ResearchProfile` —
bundled into one `StrategyContext`. `StrategyRegistry` (`register`/
`unregister`/`get`/`list`/`evaluate`) filters to strategies whose `supports()`
matched at least one `PatternMatch`; `StrategyEngine.evaluate()` then ranks
the matches deterministically by `suitability` → `confidence` →
risk-adjusted quality (`trade_plan.expected_r`) → `strategy_name`. Every
`TradingStrategy` is built on a shared `SinglePatternStrategy` base
(`app/strategy/trading_strategy.py`) since all five ship as single-pattern
archetypes — adding a sixth is a five-line subclass.

`app.strategy.attribution.build_strategy_attribution()` extends Sprint 5's
`Feature`/`FeatureContribution`/`FeatureAttribution` (three new `Feature`
members: `CONFIDENCE`, `RESEARCH_PROFILE`, `TRADE_PLANNER`) rather than a
parallel structure. `TradeJournal.record_strategy_evaluation()` archives
every ranked round as a `StrategyJournalEntry` — selected strategy, rejected
strategies, full ranking, reasons/warnings, research profile, pattern
matches — a second, parallel JSON-Lines archive alongside `JournalEntry`.
`app.journal.analytics` adds five typed, uncomputed placeholder models
(`StrategyStatistics`/`StrategyPerformance`/`StrategyComparison`/
`ProfileComparison`/`PatternPerformance`) preparing shapes for a future
analytics sprint.

56 new tests (550 total); ruff clean; the dependency-graph audit confirms no
cycles and the intended new edges (`app.strategy → {confidence, decision,
patterns, research, trade_planner}`, `app.journal → app.strategy`).

### Engineering Review

**Architectural decisions:**
- **`app/strategy/base.py` was left untouched; the new `TradingStrategy`
  interface lives in a new file, `app/strategy/trading_strategy.py`,
  instead.** The task's own framing asked for `app/strategy/base.py`, but
  that file already holds Sprint 2's `Strategy`/`MomentumWindowStrategy` (a
  market-session trading-window gate — actively used by `app.watchlist`/
  `app.main`), a genuinely different concept from "which trade-setup
  archetype fits the current pattern/confidence/regime context." Since
  Python must execute an entire module to import any name from it, adding
  `TradingStrategy` (which needs `DecisionRecord`/`ConfidenceResult`/
  `PatternMatch`/`TradePlanner` imports) to the *same file* as
  `MomentumWindowStrategy` would have forced every existing low-tier
  consumer of `app.strategy.base` to transitively load this sprint's much
  heavier dependency chain, just by importing a time-of-day gate. Keeping
  them in separate files, both still under `app.strategy`, preserves both
  the literal target package and the existing low-tier import's weight —
  the same category of naming collision as the two `PatternEngine`s
  resolved in *Pattern Subsystem Consolidation*, but resolved by separating
  concerns within one package rather than merging two implementations of
  one concept, since these were never actually the same concept.
- **`StrategyEngine` runs after `DecisionEngine`, not before it**, contrary
  to the illustrative diagram the task was scoped with ("Pattern Engine →
  Strategy Engine → Trade Planner → Decision Engine → Journal"). The task's
  own input list for `StrategyEngine` names `DecisionRecord` as a required
  input, which is only possible once `DecisionEngine.decide()` has already
  run — the diagram and the input list were mutually inconsistent, and the
  input list is authoritative (a concrete typed dependency beats an
  illustrative sketch). `docs/CORE_SPEC.md`'s Decision Pipeline and
  `docs/ARCHITECTURE.md`'s Research Pipeline diagrams both reflect the
  corrected order.
- **`required_profile()` is informational only, never a gate.** A
  `TradingStrategy` reports which `ResearchProfile.name` it was designed
  around, but `StrategyRegistry`/`StrategyEngine` never filter or re-rank on
  it — only on `supports()` (pattern presence). Gating suitability on a
  profile would have made a profile a de facto "this strategy is the right
  one" trading-style endorsement, directly contradicting *Research
  Profiles*' "configuration only, never a recommendation" design (see
  `docs/CORE_SPEC.md`'s Configuration Philosophy).
- **Every shipped strategy's `required_market_regime()` returns `BULL`.** A
  documented placeholder assumption (see *Assumptions introduced* below),
  reflecting this platform's long-only, momentum-focused scope end to end —
  not independently tuned per strategy.
- **`trade_plan()` delegates to the existing `TradePlanner`; `evaluate()`
  never recomputes entry/stop/target math or pattern detection.** Kept
  consistent with every "don't duplicate what an earlier engine already
  computed" convention in this codebase (`FeatureAttribution`,
  `PatternTaggingStage`'s delegation to `app.patterns`, etc.).
- **`StrategyRegistry.list()` (not `.all()`, unlike `PatternRegistry`/
  `ResearchProfileRegistry`)** — matches the task's own naming, accepted as
  a deliberate, harmless inconsistency rather than silently "fixing" it to
  match the other two registries' convention.

**Tradeoffs accepted:**
- `StrategyContext` carries a `risk_settings: RiskSettings` field the task's
  own five-input list didn't name explicitly — added because every
  strategy's `trade_plan()` calls `TradePlanner.plan()`, which requires one,
  and the alternative (recomputing entry/stop/target logic inside each
  strategy instead) would have duplicated `TradePlanner`, a worse outcome
  than one small, documented, defaulted addition to the context model.
- `app.strategy`'s Sprint 6 addition depends on `app.confidence`,
  `app.decision`, `app.patterns`, `app.trade_planner`, and `app.research` —
  a real, heavier dependency footprint than a "leaf" package, accepted
  because the alternative (a brand-new top-level package, e.g.
  `app.strategy_engine`) would have deviated further from the task's
  explicit "Create: app/strategy/" instruction than keeping one package with
  two tiers, carefully separated at the file level.
- `app.strategy.attribution.build_strategy_attribution()` extends the
  `Feature` enum (adding `CONFIDENCE`/`RESEARCH_PROFILE`/`TRADE_PLANNER`)
  rather than defining a parallel `StrategyFeature` enum — ties `app.research`
  and `app.strategy` together a little more tightly than two fully separate
  taxonomies would, but avoids the "two overlapping attribution systems"
  problem the *Pattern Subsystem Consolidation* round exists to have fixed
  once already.

**Technical debt:**
- The five shipped strategies are placeholders, same caveat as the original
  8-pattern library: `SinglePatternStrategy`'s suitability formula (pattern
  confidence, minus a flat `regime_mismatch_penalty` on mismatch) is a
  simple v1 heuristic, not tuned or backtested against real historical data.
- `app.journal.analytics`'s five models have no `compute_*()` functions yet
  — shapes only, per the task's own scope ("do not calculate statistics
  yet"). A future analytics sprint needs to actually fill them in from
  `TradeJournal.all_entries()`/`all_strategy_entries()`.
- No CLI wiring yet — `StrategyEngine`/`TradeJournal.record_strategy_evaluation()`
  aren't called from `app.main` or `app.pipeline`, the same "built, not yet
  integrated into the CLI" status Sprint 5's `app.trade_planner`/
  `app.research` still have.
- `StrategyContext.market_regime` duplicates `context.decision.market_regime`
  as its own field rather than strategies reading it off `context.decision`
  — kept for directness (matching the task's own explicit five-input list)
  at the cost of a value that could, in principle, be constructed
  inconsistently with `decision.market_regime` by a careless caller (nothing
  currently enforces they match).

**Assumptions introduced:**
- That every strategy's preferred regime is `BULL` — inherited from this
  platform's existing long-only scope everywhere else, not independently
  chosen per strategy archetype (e.g. whether `VwapBounceStrategy` might
  reasonably be regime-agnostic was not investigated).
- That a flat `regime_mismatch_penalty` (30.0, `StrategySettings`) is a
  reasonable suitability deduction — an arbitrary placeholder, not derived
  from any historical win-rate data (none exists yet — Paper
  Trading/Backtester, Sprints 8/10, are still unbuilt).
- That "risk-adjusted quality" (Part 5 of the task) is best represented by
  `trade_plan.expected_r` rather than a new computed metric — chosen because
  `TradePlanner` already produces it and reusing an existing typed value
  beats inventing a new one, but not validated against what "risk-adjusted"
  should mean once real trade outcomes exist.

**What should be validated before Sprint 7:**
- Decide whether `StrategyEngine`/`TradeJournal.record_strategy_evaluation()`
  should be wired into `app.main`'s `scan --with-decision` path (or a new
  CLI flag) — built and tested, but not yet reachable from the CLI, the same
  status Sprint 5's outputs had before *Research Profiles* wired
  `--profile` in.
- Confirm the corrected Decision Pipeline ordering (`DecisionEngine` before
  `StrategyEngine`) against whatever Sprint 7 actually needs — if a future
  sprint wants `StrategyEngine` to run *before* a decision is finalized
  (e.g. to let a strategy's suitability influence `DecisionEngine`'s own
  gates), that's a real, different architecture from what this round built,
  not a small extension of it.
- Historically validate `SinglePatternStrategy`'s regime-mismatch penalty
  and each strategy's assumed preferred regime once real win-rate data
  exists, the same "not tuned/backtested" caveat every prior pattern/
  confidence threshold in this codebase carries.
- Re-run the dependency-graph/cycle audit once more after any further
  `app.strategy`/`app.journal` work, confirming `app.strategy`'s two tiers
  stay cleanly separated at the file level as more strategies are added.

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

The plugin architecture was delivered early, in Sprint 5 (`app/patterns/` —
see *Research Engine Foundation* above); the two-pattern-engine question
Sprint 5 left open was resolved in a follow-on Pattern Subsystem
Consolidation round (see above) — **migrated**, not kept separate:
`app.patterns` is now the single implementation, and
`app.scanner.pattern_engine.PatternTaggingStage` (renamed from
`PatternEngine`) is a thin adapter over it. `NEW_HIGH`/`HIGHER_HIGHS_HIGHER_LOWS`
(the two patterns that question left undecided) were ported in as
`NewHighDetector`/`HigherHighsHigherLowsDetector`, resolving that too.
What's still genuinely Sprint 6 scope:

- Whether `ScanCandidate.patterns`/`PatternType` should be extended to
  cover the other 7 detectors (ORB, VWAP Bounce, Gap and Go, EMA Pullback,
  High Tight Flag, Flat Top Breakout, ABCD) -- reconciliation was
  deliberately scoped as distinct from expansion; this is the expansion.
- Tuning/backtesting the 11 detectors' thresholds — deliberately a v1
  heuristic throughout ("focus on architecture," not optimized rules), the
  same way `ScoringEngine`/`MarketRegimeEngine` were on delivery.
- The `app.indicators`/`app.watchlist` → `app.scanner` layering wart (see
  the pre-Sprint-5 housekeeping entry above) — still unresolved; the
  Pattern Subsystem Consolidation round deliberately didn't extend it
  further, but didn't fix the pre-existing instance either.

Support/Resistance level detection was delivered early, in Sprint 3
(`app.indicators.support_resistance`) — not needed here anymore.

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
