# MomentumAI Core Specification

**Status: frozen as of Sprint 5 ("Research Engine Foundation"), amended for Sprint 6
("Strategy Evaluation Engine").** This document is the architectural contract for
MomentumAI Core — the scanner, provider layer, confidence/decision/risk/journal
engines, the pattern/trade-planning/research foundation added in Sprint 5, and the
Strategy Evaluation Engine added in Sprint 6. Future work should **build on** what's
described here rather than change it; if a future sprint needs to change something
this document describes as stable, that's a deliberate, explicit decision (update
this document as part of that change), not an incidental side effect of adding a
feature.

This is a reference document, not a tutorial — see [README.md](../README.md) for
usage, examples, and CLI commands, and [CONTRIBUTING.md](../CONTRIBUTING.md) for how
to work on the codebase day to day.

## Project Goals

MomentumAI is a **quantitative trading research platform**, not a trading bot. Its
purpose is to discover, evaluate, and *explain* momentum trading opportunities in
small/mid-cap equities — never to place, manage, or execute a real order. Every
sprint so far has added a step in a research pipeline (scan → score → decide → plan →
journal), and Sprint 5 adds the beginning of a genuinely research-oriented layer on
top of it (pattern detection as a plugin architecture, structured feature attribution,
and a feature-vector research dataset) rather than a live-trading capability.

Three properties are non-negotiable across every package described here, and any new
code should be checked against all three before being considered done:

1. **No broker/order integration, ever.** Nothing in this codebase places, modifies,
   or cancels a real order, and nothing is scoped to start doing so without an
   explicit, separate decision to change this document.
2. **Deterministic and replay-compatible.** Every engine is a pure function of its
   typed inputs (plus, where relevant, an injectable clock) — no hidden state, no
   reliance on wall-clock time unless explicitly passed in. See *Replay Philosophy*.
3. **Explainable, not a black box.** A number with no explanation attached is a
   design smell. See *Coding Standards* and the Decision Pipeline section below.

## Package Responsibilities

| Package | Responsibility |
|---|---|
| `app.config` | The single source of truth for every threshold/weight/cap in the system, plus Research Profiles (`profiles.py` — named, swappable `ScannerSettings` override bundles; see *Configuration Philosophy*). Zero dependencies on any other `app.*` package. |
| `app.core` | Cross-cutting concerns: typed schemas (`app.core.schemas`), the generic `Stage`/`Pipeline` engine, `TradingDayEngine`, shared indicator math, logging, exceptions. Depends only on `app.config`. |
| `app.database` | SQLAlchemy engine/session/declarative base and ORM models. Infrastructure, not yet wired into any live workflow. |
| `app.providers` | The external data boundary — `interfaces/` (abstract contracts) kept separate from `implementations/` (concrete classes: `YahooMarketDataProvider` is the one live implementation; the rest are `Null*`/reserved placeholders). |
| `app.regime` | `MarketRegimeEngine` — classifies a price series into BULL/BEAR/SIDEWAYS/HIGH_VOLATILITY. |
| `app.strategy` | Two deliberately separate concepts sharing one package (see *Dependency Rules*'s Sprint 6 note for why they don't collide): (1) Sprint 2's `Strategy` interface (`can_trade(session) -> bool`, `app/strategy/base.py`) — a market-session trading-window gate — and one example implementation, `MomentumWindowStrategy`; (2) Sprint 6's `TradingStrategy` interface (`app/strategy/trading_strategy.py`) and `StrategyEngine`/`StrategyRegistry` — a plugin architecture that ranks which pattern-based trade-setup archetype (`GapAndGoStrategy`/`BullFlagStrategy`/`VwapBounceStrategy`/`OrbStrategy`/`EmaPullbackStrategy`) best fits a symbol's current `DecisionRecord`/`PatternMatch`es/`ConfidenceResult`/`RegimeType`/`ResearchProfile`. |
| `app.planner` | `TradePlannerStage` — the Sprint 2 pipeline stage that turns a scored `ScanCandidate` directly into a `Trade` idea. Superseded in spirit (not in code — both remain live) by `app.trade_planner`'s richer `TradePlan`, built on top of the newer Decision Pipeline instead of the raw scanner pipeline. |
| `app.scanner` | The momentum scanner: market data → universe → filters → scoring → indicators → pattern tagging, composed via `app.core.pipeline`. Its pattern-tagging stage (`PatternTaggingStage`) delegates to `app.patterns` rather than implementing detection itself — see the Pattern Subsystem entry below. |
| `app.indicators` | Opening Range / Support-Resistance detection, composed with reused EMA/ATR/VWAP/RVOL into one `IndicatorSnapshot`. |
| `app.watchlist` | Live tracking of scan survivors: quote cache, explainable scoring, ranking, history, rule-based alerts. |
| `app.confidence` | `ConfidenceEngine` — explainable Trade Confidence (`ConfidenceReason`-per-point, never a bare score). |
| `app.decision` | `DecisionEngine` — composes Scan/Indicator/Strategy/Confidence results into a gated `DecisionRecord` (entry/stop/targets, or none, always explained). |
| `app.risk` | `PositionSizer` — Percent Risk / Fixed Dollar Risk position sizing with configurable caps. A self-contained leaf package (see *Dependency Rules*). |
| `app.journal` | `TradeJournal` — an append-only, persistent archive of every `DecisionRecord` produced, plus (Sprint 6) every `StrategyEngine.evaluate()` round (`StrategyJournalEntry` — selected/rejected strategies, ranking, reasons/warnings, research profile, pattern matches), as a second, parallel archive. Also holds Sprint 6's analytics-preparation models (`app.journal.analytics` — `StrategyStatistics`/`StrategyPerformance`/`StrategyComparison`/`ProfileComparison`/`PatternPerformance`; typed shapes only, no computation yet). |
| `app.patterns` **(Sprint 5, consolidated)** | The **single** pattern-detection implementation in the codebase — a plugin architecture where `PatternEngine` evaluates whatever's registered in a `PatternRegistry`. 11 detectors, four of which (`new_high`, `higher_highs_higher_lows`, `range_breakout`, `bull_flag`) are also what `app.scanner`'s `PatternTaggingStage` surfaces through `ScanCandidate.patterns`; the rest are research-only for now. A leaf package, like `app.risk` — depends only on `app.core`/`app.config`, never `app.scanner`, even though `app.scanner` now depends on it. |
| `app.trade_planner` **(Sprint 5)** | `TradePlanner` — synthesizes a `DecisionRecord` with `PatternMatch`/`ConfidenceResult`/`RiskSettings` context into one final `TradePlan`. |
| `app.research` **(Sprint 5, extended Sprint 6)** | `FeatureAttribution` (structured "why" behind a score) and `FeatureVector` (a research dataset snapshot) — both built from already-computed results, never recomputing scoring logic. Sprint 6 extended the `Feature` taxonomy with `CONFIDENCE`/`RESEARCH_PROFILE`/`TRADE_PLANNER`, reused (not duplicated) by `app.strategy.attribution.build_strategy_attribution()`. |
| `app.pipeline` / `app.main` | Composition roots. Allowed to depend on nearly everything; nothing depends on them. |

## Public APIs

The stable, intended entry point per package (constructors/functions other code
should call; everything else is an implementation detail):

- `app.confidence.ConfidenceEngine.score(market, indicators, scan_result, strategy) -> ConfidenceResult`
- `app.decision.DecisionEngine.decide(scan_result, indicators, strategy, confidence) -> DecisionRecord`
- `app.risk.PositionSizer.size(request: PositionSizeRequest) -> PositionSize`
- `app.journal.TradeJournal.record(decision, confidence, indicators) -> JournalEntry`, plus `search()`/`statistics()`/`save()`/`load()`
- `app.patterns.PatternEngine.evaluate(context: PatternContext) -> list[PatternMatch]`
- `app.patterns.registry.build_pattern_registry(settings=None) -> PatternRegistry` — the wiring point for the initial pattern library
- `app.trade_planner.TradePlanner.plan(decision, pattern_match, confidence, risk_settings) -> TradePlan`
- `app.research.build_feature_attribution(scan_result, indicators, confidence, decision, pattern_match=None) -> FeatureAttribution`
- `app.research.build_feature_vector(scan_result, indicators, decision, confidence, pattern_match=None) -> FeatureVector`
- `app.strategy.engine.StrategyEngine.evaluate(context: StrategyContext) -> list[StrategyEvaluation]` — ranked, matching strategies only (Sprint 6)
- `app.strategy.registry.build_strategy_registry(settings=None) -> StrategyRegistry` — the wiring point for the initial 5-strategy library (Sprint 6)
- `app.strategy.attribution.build_strategy_attribution(evaluation, context) -> FeatureAttribution` — extends `app.research`'s attribution for a `StrategyEvaluation` (Sprint 6)
- `app.journal.TradeJournal.record_strategy_evaluation(evaluations, context) -> StrategyJournalEntry`, plus `all_strategy_entries()`/`save_strategy_entries()`/`load_strategy_entries()` (Sprint 6)
- `app.regime.MarketRegimeEngine.classify(RegimeInput) -> RegimeResult`
- `app.pipeline.build_momentum_pipeline(...) -> Pipeline`
- `app.watchlist.build_watchlist_manager(market_data, ...) -> WatchlistManager`
- `app.config.profiles.build_profile_registry(path=None) -> ResearchProfileRegistry`, `apply_profile(scanner_settings, profile) -> ScannerSettings`

## Dependency Rules

Dependency direction flows strictly one way:

```
app.config
    ↓
app.core
    ↓
app.providers, app.regime, app.strategy*, app.planner, app.risk, app.patterns  (leaves)
    ↓
app.scanner
    ↓
app.indicators, app.watchlist
    ↓
app.confidence
    ↓
app.decision
    ↓
app.trade_planner, app.research
    ↓
app.strategy†  (Sprint 6 Strategy Evaluation Engine)
    ↓
app.journal
    ↓
app.pipeline, app.main   (composition roots)
```

`app.strategy` appears twice in this diagram — deliberately, not an error. `*` is Sprint
2's `Strategy`/`MomentumWindowStrategy` (`app/strategy/base.py`), a true leaf depending
only on `app.core`. `†` is Sprint 6's `TradingStrategy`/`StrategyEngine`
(`app/strategy/trading_strategy.py`/`.engine`/`.registry`/`.context`/`.models`/
`.attribution` and the five concrete strategies), which depends on `app.confidence`,
`app.decision`, `app.patterns`, `app.trade_planner`, and `app.research` — genuinely a
much higher tier, one level above `app.trade_planner`/`app.research` since it consumes
their output types (`TradePlanner`, `Feature`/`FeatureContribution`). Both live in the
same package because they're both, loosely, "a trading strategy," but they share no
code and are kept in separate files specifically so this tier split is possible:
`app/strategy/__init__.py` re-exports only the `*` names, so existing low-tier
consumers (`app.watchlist`, `app.main`) importing from the package itself never
transitively pull in the `†` dependency chain — see `app/strategy/trading_strategy.py`'s
module docstring for the full reasoning. `app.journal` moved below `app.strategy` in
this diagram (it used to be a sibling of `app.trade_planner`/`app.research`) because
Sprint 6's `TradeJournal.record_strategy_evaluation()` needs `StrategyEvaluation` as an
input type.

Rules, checked by parsing the actual `import`/`from ... import` statements in every
`app/**/*.py` file (see the Mermaid diagram in README's *Architecture* section — it's
generated the same way, not hand-drawn):

- **`app.config` has zero dependencies on any other `app.*` package.** Every settings
  namespace (`ScannerSettings`, `ConfidenceSettings`, `DecisionSettings`,
  `RiskSettings`, `RegimeSettings`, `PatternSettings`, ...) is defined directly in
  `app/config/settings.py` — never in the domain package that uses it. A domain
  package that needs a stable import path for its own settings class (`app/risk/settings.py`,
  `app/patterns/settings.py`) re-exports from `app.config.settings` rather than
  redefining it. This was a real bug once (`RiskSettings` briefly lived in
  `app/risk/settings.py`, making `app.config` depend on `app.risk`) — see the Sprint
  4→5 housekeeping entry in `docs/ROADMAP.md`. Don't reintroduce it.
- **A domain package doesn't import a sibling** unless the dependency is genuinely
  intentional and one-directional (e.g. `DecisionEngine` consuming a
  `ConfidenceResult`; `app.trade_planner`/`app.research` consuming `app.patterns`).
  It should never import back.
- **Leaf packages (`app.risk`, `app.patterns`) don't call `get_settings()` themselves.**
  They accept a resolved settings object from the caller. This is what lets them stay
  leaves without risking a circular import through `app.config` (which would need to
  import them back to expose their settings type, if they insisted on calling
  `get_settings()` internally). Sprint 6's `app.strategy†` isn't a true leaf (see
  above) but follows the same convention anyway, for the same testability reason:
  `SinglePatternStrategy.__init__` takes a literal `regime_mismatch_penalty` default,
  and only `build_strategy_registry()` resolves from `get_settings().strategy`.
- **One documented, intentional exception**: `app.indicators` and `app.watchlist` both
  reach sideways into `app.scanner.indicators.IndicatorEngine` to reuse EMA9/EMA20/ATR
  rather than duplicating it. This predates Sprint 5, is called out in README's
  *Architecture* section (dashed edges in the diagram), and is deliberately left for
  Sprint 6 (Pattern Recognition) to resolve, not fixed opportunistically mid-sprint.
- **Composition roots (`app.main`, `app.pipeline`) may depend on anything.** Nothing
  depends on them — that asymmetry is what makes them composition roots rather than
  domain packages.

## Event Pipeline

There is no event bus (see the *Event Bus* note in `docs/ROADMAP.md` — proposed,
not built). Data flows through explicit, typed function calls, not implicit
publish/subscribe. The scanner side is a literal `Pipeline` of `Stage[TIn, TOut]`
objects (`app.core.pipeline`):

```
Market Data -> Universe Builder -> Price -> Gap -> RVOL -> Float -> Market Cap
  -> News -> Scoring -> Indicator Engine -> Pattern Engine -> Trade Planner
```

`Pipeline.run(initial)` threads each stage's output into the next, stopping early if
a stage empties the list. Individual stages are typed, but the chain itself isn't
statically verified end-to-end — keeping adjacent stages' types in sync is a manual
discipline, not a compiler guarantee.

The Decision Pipeline (below) is a second, separate flow — not a `Pipeline` of
`Stage`s, but a chain of explicit engine calls (typically wired at a CLI command or a
future orchestrator), because each step's inputs come from more than one prior
step's output (`DecisionEngine` needs `ScanResult` *and* `IndicatorSnapshot` *and*
`StrategyMatch` *and* `ConfidenceResult`, not just the previous stage's output).

## Provider Abstractions

`app.providers` is the only place external data enters the system.
`interfaces/` defines abstract contracts (`MarketDataProvider`, `NewsProvider`,
`FloatDataProvider`, `CalendarProvider`); `implementations/` holds concrete classes.
`YahooMarketDataProvider` is the one live implementation; everything else
(`polygon.py`, `finnhub.py`, `null_news.py`, `null_float_data.py`, `null_calendar.py`)
is either an unbuilt future implementation or a `NotImplementedError`-raising stub for
a data source that hasn't been chosen yet. Every stage/engine that needs external
data takes a provider as an injected dependency — never imports a concrete
implementation directly — so a new data source is a new class behind an existing
interface, not a change to every consumer.

## Decision Pipeline

The chain that turns scanner output into an explained, actionable plan:

```
ScanResult + IndicatorSnapshot + StrategyMatch
        │
        ▼
ConfidenceEngine.score()  ->  ConfidenceResult (reasons, warnings, score, confidence, grade)
        │
        ▼
DecisionEngine.decide()   ->  DecisionRecord (market_regime, entry/stop/targets or none, reasons, warnings)
        │
        ├──> PatternEngine.evaluate()  ->  list[PatternMatch]      (independent input, not derived from the above)
        │
        ├──> TradePlanner.plan(decision, pattern_match, confidence, risk_settings)  ->  TradePlan
        │
        ├──> TradeJournal.record(decision, confidence, indicators)  ->  JournalEntry (persisted)
        │
        ├──> app.research.build_feature_attribution/build_feature_vector(...)
        │
        └──> StrategyEngine.evaluate(context: StrategyContext)  ->  list[StrategyEvaluation]  (Sprint 6)
                   context bundles DecisionRecord + list[PatternMatch] + ConfidenceResult +
                   RegimeType + ResearchProfile; each StrategyEvaluation's own trade_plan
                   delegates to the *same* TradePlanner above, never a second implementation
                   │
                   └──> TradeJournal.record_strategy_evaluation(evaluations, context)
                             ->  StrategyJournalEntry (persisted, separate from JournalEntry)
```

Two important properties of this chain:

- **Nothing recomputes what an earlier step already computed.** `TradePlanner` reads
  `decision.entry`/`.stop`/`.targets` rather than re-deriving them; `FeatureAttribution`
  reads `confidence.reasons` rather than re-checking thresholds. This is enforced by
  convention and code review, not by a type system — see *Coding Standards*.
  `PatternEngine` is the one exception to "later steps only read earlier results": it
  runs independently, against its own `PatternContext`, not derived from
  `ConfidenceResult`/`DecisionRecord` — `TradePlanner`/`app.research` are what bring
  its output into the same frame as everything else.
- **The scanner pipeline consumes `app.patterns` too, separately and earlier.**
  `PatternTaggingStage` (in `app.scanner`, mid-pipeline, well before `ConfidenceEngine`
  ever runs) builds its own `PatternContext` from `candidate.bars` and evaluates a
  4-detector subset (the ones with a `PatternType` equivalent), translating the result
  back into `ScanCandidate.patterns` for `ScoringEngine`. This is the *same*
  `PatternEngine`/detector classes as the Decision Pipeline's usage above, just a
  different, earlier caller with a narrower registry — not a second implementation.
- **A `NO_TRADE` outcome is a first-class result, not an error.** `DecisionRecord`
  with `entry=None` is exactly as valid a return value as one with a full plan — every
  downstream consumer (`TradePlanner`, `TradeJournal`) is built to handle both without
  raising.
- **`StrategyEngine` runs *after* `DecisionEngine`, not before it — a deliberate
  correction, not an oversight.** Sprint 6 was originally scoped with an illustrative
  diagram reading "Pattern Engine → Strategy Engine → Trade Planner → Decision Engine
  → Journal." That ordering contradicts `StrategyContext`'s own required fields: it
  bundles a `DecisionRecord` (Sprint 6's own spec names this as an explicit input), so
  a `DecisionRecord` must already exist before `StrategyEngine.evaluate()` can run.
  This document's diagram reflects the technically correct order (`DecisionEngine` →
  `StrategyEngine`, consistent with every input type actually declared), not the
  original illustrative sketch — see `docs/ROADMAP.md`'s Sprint 6 Engineering Review
  for the full reasoning behind this correction.

`PositionSizer` sits outside this chain by design — it's a stateless calculator
(`entry`/`stop`/`account_size or fixed_risk_amount` in, `shares` out), called
independently (e.g. from the CLI) rather than wired into the Decision Pipeline itself,
since sizing decisions are meant to be made by whatever's presenting a `TradePlan` to
a human, not baked into the plan itself.

## Replay Philosophy

No replay driver exists yet (see the *Market Replay* note in `docs/ROADMAP.md` —
proposed, not built), but every engine in Core is already replay-*compatible* by
construction:

- **No engine reads the wall clock directly** unless a caller chooses not to pass
  `now`. `TradingDayEngine.get_session()`, `WatchlistManager.refresh()`,
  `ConfidenceEngine.score()`, `DecisionEngine.decide()`, `TradeJournal.record()`
  (via the `DecisionRecord.timestamp` it's given), and `TradePlanner.plan()` all take
  an injectable `now`/derive their timestamp from a passed-in object.
- **`MarketDataProvider` is abstract.** `YahooMarketDataProvider` is the only live
  implementation; a future `ReplayMarketDataProvider` implementing the same interface
  wouldn't require changing any downstream stage or engine.
- **Every engine is a pure function of its typed inputs.** Given the same
  `PatternContext`/`ScanResult`/`IndicatorSnapshot`/etc., every engine in this
  document returns the same output, every time — no engine mutates shared state or
  depends on call order (`PatternRegistry`'s `register()`/`unregister()` mutate the
  registry itself, but `evaluate()` doesn't mutate anything, and detector order
  doesn't affect which patterns fire, only the order of `PatternMatch`es returned).
- **One open nuance**, unchanged since it was first noted: `get_price_history()`/
  `get_intraday_bars()`'s `period`/`interval` strings (`"3mo"`, `"1d"`) are relative to
  *now* by convention — a replay provider would need to resolve "now" as the replay
  position, not the real wall clock.

## Configuration Philosophy

**One single source of truth**: `app/config/settings.py`. Every threshold, weight,
points value, or cap in the system is a field on a settings class defined there
(`ScannerSettings`, `ConfidenceSettings`, `DecisionSettings`, `RiskSettings`,
`RegimeSettings`, `PatternSettings`, `StrategySettings`), nested under the top-level
`Settings` and resolved via `get_settings()` (env-var driven,
`MOMENTUMAI_<NAMESPACE>__<FIELD>`, cached after first access). Nothing is a bare
literal buried in engine logic.

Two conventions every settings addition follows:

1. **Constructor defaults mirror settings defaults.** A class that uses a settings
   value (e.g. `BullFlagDetector(pole_bars=5, ...)`) keeps its own matching
   constructor defaults, so it stays directly usable/testable standalone without
   needing `get_settings()` at all — but production wiring (`build_pattern_registry()`,
   `build_scan_stages()`, CLI commands) always resolves from `get_settings()`, never
   from the class's own literal defaults.
2. **Leaf packages don't import `app.config` for their own settings type** — see
   *Dependency Rules*. `app/risk/settings.py` and `app/patterns/settings.py` are thin
   re-export shims; the class itself is defined in `app/config/settings.py`.

### Research Profiles

One deliberate extension to "one single source of truth," added after Sprint 5:
**Research Profiles** (`app/config/profiles.py`) are named, swappable bundles of
`ScannerSettings` overrides for re-running the same deterministic pipeline under a
different research hypothesis (e.g. `aggressive`: loose gap/RVOL/float thresholds;
`conservative`: tight ones) — see the module's own docstring for the full rationale.
They exist to support historical validation, replay, parameter tuning, and
experimentation; a profile name (`aggressive`/`conservative`) describes how loose or
strict its screening is, not a trading-style recommendation.

This is a second configuration mechanism, deliberately distinct from the env-var-driven
`Settings` singleton above, because profiles need to be *selectable and swappable at
runtime* (`scan --profile aggressive`), not fixed per-process the way `MOMENTUMAI_*`
env vars are:

- **`ResearchProfile`** — a frozen pydantic model, fields named identically to the
  `ScannerSettings` fields they can override (`price_min`, `price_max`, `gap_min_pct`,
  `rvol_min`, `float_max`), all optional. Contains only configurable parameters, never
  trading logic.
- **`apply_profile(scanner_settings, profile) -> ScannerSettings`** — resolves a
  profile's non-`None` fields onto a `ScannerSettings` via `model_copy(update=...)`,
  same mechanism the CLI's individual `--min-price`/etc. overrides already used before
  profiles existed. Never mutates its input.
- **`ResearchProfileRegistry`** — `register`/`unregister`/`get`/`all`, mirroring
  `app.patterns.PatternRegistry`'s exact convention.
- **`build_profile_registry()`** seeds a built-in `default` profile (no overrides —
  preserves current behavior unmodified, satisfying the same "safe to add, changes
  nothing until asked" property `RiskSettings`'s uncapped defaults have) plus whatever
  `app/config/research_profiles.yaml` defines. The YAML file is optional — its absence
  never breaks anything, only the `default` profile is guaranteed to exist without it.

**The critical property**: profile resolution happens *before* any engine or detector
is constructed — `PatternEngine`, every `PatternDetector`, `ScoringEngine`, and every
scanner stage receive an ordinary, already-resolved `ScannerSettings`/`PatternSettings`
and have no notion that a "profile" concept exists. This is what keeps every engine in
this document deterministic and replay-compatible *regardless of which profile
produced its settings* — a profile is not a runtime branch inside an engine, it's a
different value for the same typed input those engines already accepted.

## Testing Philosophy

- **Every engine/schema/CLI command has unit tests** — one test file per module,
  named after the module it tests (`test_confidence_engine.py`,
  `test_patterns_bull_flag.py`, `test_trade_planner_planner.py`, ...). 500+ tests as
  of Sprint 6.
- **Typed fakes over mocks.** `tests/conftest.py`'s `Fake*Provider` classes and
  `make_*` factory functions build real typed objects with canned data, so a test
  exercises the real code path a mock would bypass.
- **Cover the gates, not just the happy path** — missing data, threshold boundaries
  (at/above/below), and the "nothing fired" case get their own test, for every engine
  that has gates (`DecisionEngine`'s three entry gates, every `PatternDetector`'s
  firing conditions, etc.).
- **CI (`tests.yml` + `lint.yml`) must pass on every PR** — see CONTRIBUTING.md.

## Coding Standards

(Full detail in [CONTRIBUTING.md](../CONTRIBUTING.md)'s *Coding Standards* section;
summarized here as part of the architectural contract.)

- Everything typed — every input/output is a frozen Pydantic model, never a raw
  `dict`.
- Config-driven, nothing hardcoded (see *Configuration Philosophy*).
- Explainable, not a black box — anything that awards points or makes a decision
  says why (`ConfidenceReason`, `DecisionRecord.reasons`/`.warnings`, `PatternMatch.reasons`,
  `FeatureContribution.explanation`).
- Dependency direction flows one way (see *Dependency Rules*) — checked, not assumed.
- Docstrings and type hints on every public class/function.
- No broker/order execution, ever (see *Project Goals*).
- Ruff is the formatter and linter (line length 100, rule set `E, F, I, UP, B, SIM`).

## Amending This Document

This document describes Core as of Sprint 5, amended for Sprint 6. If a future
sprint needs to change something described here as stable (a dependency direction, a
settings convention, a public API signature), that change should update this document
explicitly, in the same PR, rather than letting the document silently go stale. A
CORE_SPEC.md that doesn't match the code is worse than no CORE_SPEC.md at all.
