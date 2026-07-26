# MomentumAI

AI-assisted momentum trading research and paper trading platform.

See [docs/ROADMAP.md](docs/ROADMAP.md) for the sprint-by-sprint product
backlog — every coding session starts there. See
[docs/CORE_SPEC.md](docs/CORE_SPEC.md) for the architectural contract
(package responsibilities, dependency rules, replay/configuration/testing
philosophy), frozen as of Sprint 5, and
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the data-flow view (how a
request actually moves through the system end to end). See
[CONTRIBUTING.md](CONTRIBUTING.md) for the engineering handbook — setup,
coding standards, branching, and release process.

## Sprint 1

Sprint 1 establishes the project's foundation: configuration, logging, the
database layer, initial persistence models, a Market Regime Engine, and a
generic Pipeline Engine that the scanner and trade planner plug into.
**Broker integration is intentionally out of scope.**

## Sprint 2

Sprint 2 turns the scanner into a real momentum scanner: Market Cap,
Premarket High, VWAP, EMA9/EMA20, ATR, and a Bull Flag pattern join
Price/Gap/RVOL/Float/News; every candidate gets a weighted 0-100 score. It
also adds a Trading Day Engine — a market-session clock that a `Strategy`
can query to decide whether it's allowed to trade right now. Every scanner
threshold and scoring weight now comes from `ScannerSettings` (see
*Configuration*) rather than literals scattered across the pipeline code.
It also originally added a geometric-mean `ConfidenceEngine` — since replaced
by an explainable one, see *Confidence Engine*.

## Sprint 3 — Live Watchlist Engine

Retargeted from the original "Market Data" placeholder theme to what's
actually being built now. A `WatchlistManager` (`app/watchlist/`) tracks
scanner survivors live through the day: a thread-safe TTL `QuoteCache`
(`update()`/`get()`/`all_quotes()` for direct access, `get_quote()` for the
fetch-or-cache workflow), the scanner's `IndicatorEngine` reused (not
duplicated), an explainable `WatchlistScorer` that returns a
`list[ScoreReason]` alongside every score (weights config-driven via
`ScannerSettings`, see `build_watchlist_manager()`), candidate ranking
(`rank_candidates()`), a `WatchlistHistory` for tracking entries over time,
and a rule-based `AlertEngine`/`AlertRule` framework whose `Alert`s carry
the firing entry's own reasons (evaluation only — no Discord/email delivery
yet, see the Event Bus note in the roadmap). A separate `app/indicators/`
package adds Opening Range and Support/Resistance detection (new) and
composes them with EMA9/EMA20/ATR/VWAP/RVOL (reused, not duplicated) into
one typed `IndicatorSnapshot`. The market data provider stays abstract
throughout, so none of this needed broker integration.

## Stack

- Python 3.12
- Poetry for dependency management
- SQLAlchemy 2.x (declarative, typed ORM)
- Pydantic v2 / pydantic-settings
- Typer CLI
- Loguru
- Ruff (lint)
- Pytest

## Structure

```
app/
  config/     - Pydantic Settings, sourced from env vars / .env
  core/       - cross-cutting concerns: logger, exceptions, schemas, Pipeline Engine,
                Trading Day Engine, shared indicator math (VWAP/premarket-high/RVOL)
  database/   - SQLAlchemy engine/session (Database), declarative Base, ORM models
  regime/     - Market Regime Engine: classification logic
  providers/  - interfaces/ (abstract contracts) separate from implementations/ (concrete
                classes), so interfaces stay stable as providers are added
  scanner/    - scan stages: market data, universe, filters, indicators, patterns, scoring
  planner/    - Trade Planner: turns scored candidates into trade plans
  strategy/   - two concepts, kept in separate files (see Architecture): Sprint 2's
               Strategy interface (can_trade(session) -> bool, base.py) plus an
               example strategy, AND Sprint 6's Strategy Evaluation Engine
               (trading_strategy.py, engine.py, registry.py, context.py, models.py,
               attribution.py, plus 5 concrete strategies -- see Strategy Evaluation
               Engine)
  engine/     - orchestration layer; entirely placeholders today (see Confidence Engine)
  watchlist/  - live tracking of scan survivors: quote cache, ranking, scoring, alerts,
               history (favorites.py is the only remaining placeholder)
  indicators/ - Opening Range + Support/Resistance (new), composed with reused
               EMA/ATR/VWAP/RVOL into one IndicatorSnapshot
  confidence/ - explainable Trade Confidence: models.py, weights.py, reasons.py, engine.py
               (see Confidence Engine)
  decision/   - final per-candidate DecisionRecord: models.py, record.py, engine.py
               (see Decision Engine)
  risk/       - per-trade Position Sizing Engine: models.py, settings.py,
               position_sizer.py (see Position Sizing Engine)
  journal/    - Trade Journal: trade.py, statistics.py, journal.py, plus Sprint 6's
               strategy_entry.py (StrategyJournalEntry) and analytics.py (typed,
               uncomputed placeholder models -- see Trade Journal)
  patterns/   - Pattern Engine plugin architecture: base.py, engine.py, registry.py,
               context.py, models.py, plus 11 detectors -- the single pattern
               implementation in the codebase (see Pattern Engine)
  trade_planner/ - TradePlanner: models.py, planner.py (see Trade Planner)
  research/   - FeatureAttribution + FeatureVector: feature_attribution.py,
               feature_vector.py (see Feature Attribution & Feature Vectors)
  pipeline.py - composes the full Market Data -> Trade Planner chain
  main.py     - Typer CLI entrypoint
tests/        - unit tests (pytest)
data/logs/    - application log files (rotated)
```

See [docs/CORE_SPEC.md](docs/CORE_SPEC.md) for the full architectural
contract -- package responsibilities, dependency rules, and the philosophy
behind configuration/testing/replay, frozen as of Sprint 5, amended for
Sprint 6.

Other top-level packages (`dashboard/`, `paper/`, `utils/`, `analytics/`)
are placeholders reserved for later sprints (`watchlist/` graduated out of
this list in Sprint 3, `risk/` partially graduated in Sprint 4 PR #4,
`patterns/` graduated in Sprint 5 -- see below and the relevant sections;
portfolio-wide exposure limits/risk rules, the rest of `app/risk/`'s
eventual scope, are still unbuilt). `analytics/` reserves its intended file
shape for trade/portfolio analytics kept separate from paper trading
execution (`performance.py`, `statistics.py`, `expectancy.py`,
`equity_curve.py`, `sharpe.py`, `drawdown.py`). `app/engine/` is mostly the
same kind of reservation
— a possible future unified orchestration layer (`scanner_engine.py`,
`score_engine.py`, `regime_engine.py`, `pattern_engine.py`,
`risk_engine.py`) instead of engine classes colocated with their domain
package. It used to have one real inhabitant, `confidence_engine.py`, but
that was replaced by `app/confidence/` (see *Confidence Engine* below), so
every file in `app/engine/` is a placeholder again today. The real, working
engines used by the live pipeline remain `app/regime/engine.py`
(`MarketRegimeEngine`), `app/scanner/scoring.py` (`ScoringEngine`), and
`app.patterns.PatternEngine` (chart patterns — `app/scanner/pattern_engine.py`
now holds `PatternTaggingStage`, a thin adapter delegating to it, not a
second implementation; see *Pattern Engine* below).

## Architecture

Dependency direction is meant to flow strictly downward: `app.config` is the
innermost layer (zero dependencies on any other `app.*` package — every
domain package reads settings from it, never the reverse), `app.core` sits
just above it (cross-cutting: schemas, logger, Pipeline Engine, Trading Day
Engine), and every domain package builds on those two without depending on
its siblings unless the dependency is genuinely intentional (e.g.
`DecisionEngine` consuming a `ConfidenceResult`). `app.main`/`app.pipeline`
are composition roots — they're allowed to depend on nearly everything,
since wiring it all together is their entire job; nothing depends on them.

```mermaid
graph TD
    config["app.config"]
    core["app.core"]
    database["app.database"]
    providers["app.providers"]
    regime["app.regime"]
    strategy["app.strategy"]
    planner["app.planner"]
    risk["app.risk"]
    scanner["app.scanner"]
    indicators["app.indicators"]
    watchlist["app.watchlist"]
    confidence["app.confidence"]
    decision["app.decision"]
    journal["app.journal"]
    patterns["app.patterns"]
    trade_planner["app.trade_planner"]
    research["app.research"]
    analytics["app.analytics (placeholder)"]
    pipeline["app.pipeline"]
    main["app.main (CLI)"]

    core --> config
    database --> core
    providers --> core
    regime --> core
    strategy --> core
    planner --> core
    risk --> config

    scanner --> core
    scanner --> providers
    scanner --> config
    scanner --> patterns

    indicators --> core
    indicators --> providers
    watchlist --> core
    watchlist --> providers
    watchlist --> strategy
    watchlist --> config
    indicators -.->|"reuses EMA/ATR,\nnot duplicated"| scanner
    watchlist -.->|"reuses IndicatorEngine,\nnot duplicated"| scanner

    confidence --> core
    confidence --> config
    decision --> confidence
    decision --> core
    decision --> config
    journal --> decision
    journal --> confidence
    journal --> core
    journal --> strategy_engine

    patterns --> core
    patterns --> config
    trade_planner --> decision
    trade_planner --> confidence
    trade_planner --> patterns
    trade_planner --> config
    research --> decision
    research --> confidence
    research --> patterns
    research --> core

    strategy_engine["app.strategy (Sprint 6 tier)"]
    strategy_engine --> decision
    strategy_engine --> confidence
    strategy_engine --> patterns
    strategy_engine --> trade_planner
    strategy_engine --> research
    strategy_engine --> config

    pipeline --> scanner
    pipeline --> planner
    pipeline --> providers
    pipeline --> core
    pipeline --> config
    main --> scanner
    main --> watchlist
    main --> indicators
    main --> confidence
    main --> decision
    main --> risk
    main --> journal
    main --> regime
    main --> database
    main --> providers
    main --> strategy
    main --> config
    main --> core

    classDef root fill:#4a5568,color:#fff,stroke:#333;
    classDef leaf fill:#2f855a,color:#fff,stroke:#333;
    classDef placeholder fill:#718096,color:#fff,stroke:#333,stroke-dasharray: 4 2;
    classDef strategyEngine fill:#6b46c1,color:#fff,stroke:#333;
    class main,pipeline root;
    class config,core leaf;
    class analytics placeholder;
    class strategy_engine strategyEngine;
```

Solid arrows are real `import` edges (source depends on target); dashed
arrows are the one deliberate wart in the graph, flagged rather than hidden:
`app.indicators` and `app.watchlist` both reach *sideways* into
`app.scanner` to reuse `app.scanner.indicators.IndicatorEngine`
(EMA9/EMA20/ATR) instead of duplicating it. It's a real, if unusual,
same-level dependency — documented back in Sprint 3 (see *Indicators*
below), and (unlike the two-pattern-engine question that used to sit next to
it) still unresolved as of the Pattern Subsystem Consolidation round — see
docs/ROADMAP.md's Sprint 6 entry. Every other edge in the graph points
strictly downward, and there are no cycles (verified by walking the actual
`import`/`from ... import` statements in every `app/**/*.py` file, not
inferred from the docs). `scanner --> patterns` is new since Sprint 5 (the
scanner's pattern tagging now delegates to `app.patterns` instead of
duplicating its own detection logic — see *Pattern Engine*) and is *not* a
wart: `app.patterns` stays a leaf (`app.scanner` depends on it, never the
reverse), consistent with every other leaf-tier package.
`app.analytics`/`app.dashboard`/`app.paper` are reserved, placeholder
packages (docstring-only files, no imports either way) — they render with
no edges because there's no code in them yet. `app.trade_planner` and
`app.research` (Sprint 5) are real but not yet wired into `app.main`/
`app.pipeline` — a natural next step, not done here since neither sprint
was scoped to CLI integration.

**`strategy` and `strategy_engine` are the same package, drawn as two nodes
deliberately** (Sprint 6 — Strategy Evaluation Engine). `app.strategy` sits
at two genuinely different tiers: the `strategy` node is Sprint 2's
`Strategy`/`MomentumWindowStrategy` (`app/strategy/base.py`), a true leaf
depending only on `app.core` — the same node `app.watchlist`/`app.main`
have always depended on. `strategy_engine` is Sprint 6's `TradingStrategy`/
`StrategyEngine`/`StrategyRegistry` (`app/strategy/trading_strategy.py`/
`.engine`/`.registry`/`.context`/`.models`/`.attribution`, plus five
concrete strategies) — a much higher tier, depending on `app.confidence`/
`app.decision`/`app.patterns`/`app.trade_planner`/`app.research`. They're
split into separate files specifically so this is possible: importing
`MomentumWindowStrategy` from the package never transitively pulls in the
Sprint 6 dependency chain, since `app/strategy/__init__.py` only re-exports
the Sprint 2 names. `app.journal → app.strategy_engine` is the one new edge
this adds elsewhere in the graph — `TradeJournal.record_strategy_evaluation()`
needs `StrategyEvaluation` as an input type. See *Strategy Evaluation
Engine* below and docs/ROADMAP.md's Strategy Evaluation Engine entry for the
full reasoning.

## Setup

```bash
poetry install
```

## Configuration

Settings are read from environment variables prefixed `MOMENTUMAI_`, or from
a `.env` file in the project root. See `app/config/settings.py` for defaults
(app name, log level/dir, database URL).

Every scanner threshold and scoring weight lives in the nested
`ScannerSettings` (`settings.scanner`) — universe/price/gap/RVOL/float/market
cap/news thresholds, all `ScoringEngine` weights and reference values,
Indicator Engine periods, and Trade Planner risk params. Pattern detection
thresholds are a separate namespace, `PatternSettings` (`settings.patterns`)
— one settings surface for every `app.patterns` detector, whether it's part
of the original research library or (like `new_high`/`bull_flag`) also
surfaced through the scanner's `PatternTaggingStage`. Neither namespace has
anything hardcoded; `build_scan_stages()` and `build_momentum_pipeline()`
always resolve from `get_settings().scanner`/`get_settings().patterns`
unless you pass a `settings=`/`pattern_settings=` override. Nested env vars
use a double
underscore: `MOMENTUMAI_SCANNER__PRICE_MIN=2.5`. To override just one or two
values without touching the environment, copy the settings object:

```python
from app.config.settings import get_settings

scanner_settings = get_settings().scanner.model_copy(update={"price_min": 2.0})
```

## Research Profiles

A **Research Profile** is a named, swappable bundle of `ScannerSettings`
overrides for re-running the same deterministic pipeline under a different
research hypothesis — historical validation, replay, parameter tuning,
experimentation. **Not** a trading-style recommendation: `aggressive`/
`conservative` describe how loose or strict a hypothesis' screening is, not
an endorsement of either as a real trading approach.

```python
from app.config.profiles import apply_profile, build_profile_registry
from app.config.settings import get_settings

registry = build_profile_registry()          # loads app/config/research_profiles.yaml
aggressive = registry.get("aggressive")
scanner_settings = apply_profile(get_settings().scanner, aggressive)
```

Ships with `default` (no overrides — always exists, even without a YAML
file), `aggressive`, `conservative`, `small_cap`, `large_cap` (see
`app/config/research_profiles.yaml`, editable without touching Python).
`momentumai scan --profile aggressive` applies one before running; any
individual `--min-price`/`--min-gap-pct`/etc. flag still overrides on top
of it. `momentumai research-profiles` lists what's available.

Profile resolution happens *before* the scanner pipeline (or `PatternEngine`,
or any other engine) is constructed — nothing downstream knows a profile
was involved, which is what keeps every engine deterministic and
replay-compatible regardless of which profile produced its settings. See
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for where this fits in the
full pipeline, and `docs/CORE_SPEC.md`'s Configuration Philosophy section
for the full design rationale.

## CLI usage

```bash
poetry run momentumai show-config
poetry run momentumai init-db
poetry run momentumai classify AAPL --prices 100,101,99,103,105
poetry run momentumai scan --symbols AAPL,TSLA,LTRY --min-price 1 --max-price 20
poetry run momentumai scan --symbols AAPL,TSLA --profile aggressive
poetry run momentumai research-profiles
poetry run momentumai scan --symbols AAPL,TSLA --with-confidence
poetry run momentumai scan --symbols AAPL,TSLA --with-decision --journal-path data/journal.jsonl
poetry run momentumai journal-stats --journal-path data/journal.jsonl
poetry run momentumai size-position --account-size 25000 --entry 5.40 --stop 5.10 --risk-pct 1.0
poetry run momentumai watchlist --symbols AAPL,TSLA --score-threshold 70 --with-indicators
```

## Market Regime Engine

`MarketRegimeEngine.classify()` takes a `RegimeInput` (symbol + price series)
and returns a `RegimeResult` (`RegimeType.BULL/BEAR/SIDEWAYS/HIGH_VOLATILITY`
with a confidence score and metrics). Classification is a pure function of
the price series — no data ingestion or broker connectivity is involved.

## Providers

`app/providers/` defines the external data boundary as typed interfaces,
kept in a separate subpackage from their implementations so the interfaces
stay stable as providers are added:

- `interfaces/` — one abstract contract per data type: `market_data.py`
  (`MarketDataProvider` + the `closing_prices()` helper), `news.py`
  (`NewsProvider`), `float_data.py` (`FloatDataProvider` + `FloatData`),
  `calendar.py` (`CalendarProvider` + `CalendarEvent`/`CalendarEventType`).
  Each returns frozen Pydantic models.
- `implementations/` — concrete classes. `yahoo.py`'s
  `YahooMarketDataProvider` is the one real, live implementation (backed by
  `yfinance`: daily `PriceBar` history via `get_price_history`, today's
  intraday `IntradayBar`s including premarket via `get_intraday_bars`,
  `prepost=True`). `polygon.py`/`finnhub.py` are placeholders for future
  `MarketDataProvider` implementations — not yet built, no live API
  connection. `null_news.py`, `null_float_data.py`, `null_calendar.py` each
  raise `NotImplementedError`; no data source has been chosen yet for
  those three — swap in a real implementation behind the same interface
  when one is.

`app/core/schemas/` holds every domain model as the innermost layer
(providers/scanner/planner depend on it, not the other way around):
`PriceBar`/`IntradayBar` (bar data), `StockQuote` (a single point-in-time
quote, with an optional `previous_close` for advance/decline-style
comparisons), `MarketSnapshot` (multiple quotes at a point in time, tagged
with a `MarketSession`), `ScanCandidate`/`ScanResult`, `NewsItem`, `Trade`,
`RegimeInput`/`RegimeResult`, `StrategyMatch` (whether a `Strategy` matched
a symbol and its win rate, see *Confidence Engine*). `StockQuote`/
`MarketSnapshot` aren't wired into any provider or pipeline stage yet —
they're typed and ready for when a live quote source is chosen (the
Confidence Engine is the first consumer, built directly against them).

## Pipeline Engine

MomentumAI is built around one generic engine (`app/core/pipeline.py`)
instead of a one-shot `scan()` function: every step — data fetching,
filtering, scoring, pattern detection, trade planning — is a `Stage[TIn,
TOut]` that plugs into a `Pipeline`. `Pipeline.run(initial)` threads each
stage's output into the next and stops early once a stage empties the list.
Stages are individually typed, but the chain itself isn't statically
verified end-to-end — keep adjacent stages' types in sync by hand.

`app/pipeline.py`'s `build_momentum_pipeline()` assembles the full chain:

```
Market Data -> Universe Builder -> Price Filter -> Gap Filter -> RVOL Filter
  -> Float Filter -> Market Cap Filter -> News Filter -> Scoring Engine
  -> Indicator Engine -> Pattern Engine -> Trade Planner
```

- **Market Data** (`MarketDataStage`) fetches daily price history via
  `MarketDataProvider.get_price_history` (-> `ScanCandidate.bars`) and
  today's intraday bars via `get_intraday_bars`, reducing the latter to two
  derived facts: `vwap` (cumulative typical-price x volume / volume from
  9:30 ET onward) and `premarket_high` (max high before 9:30 ET). Every
  later stage reads these instead of re-fetching.
- **Universe Builder** (`UniverseBuilderStage`) drops symbols with
  insufficient history, establishing the eligible working set.
- **Price / Gap / RVOL Filter** (`app/scanner/stages.py`) filter on
  `candidate.bars` alone — no provider dependency.
- **Float Filter** always attaches `shares_float`/`shares_outstanding` from
  `FloatDataProvider` (only excluding when `max_float` is set) so Market Cap
  and Scoring can use them even when you're not filtering on float directly.
- **Market Cap Filter** computes `price x shares_outstanding` once both are
  available.
- **News Filter** always attempts to tag a `catalyst` (`FDA`, `EARNINGS`,
  `M&A`, `OFFERING`, `UPGRADE` — simple keyword match against the latest
  headline) and only excludes candidates when `require_headline=True`.
- **Float / News Filter** both log a warning and pass candidates through
  un-enriched if the underlying provider is still a `Null*Provider` stub, so
  the pipeline stays runnable before those data sources are chosen.
- **Scoring Engine** (`ScoringEngine`, `app/scanner/scoring.py`) — see
  *Scoring* below. Runs mid-pipeline (not last) so Indicator/Pattern Engine
  and Trade Planner still see `candidate.bars`.
- **Indicator Engine** (`app/scanner/indicators.py`) computes `ema9`,
  `ema20`, and `atr` (Wilder-style true range average, period 14) from
  `candidate.bars`.
- **Pattern Engine** (`PatternTaggingStage`, `app/scanner/pattern_engine.py`)
  tags candidates with deterministic chart patterns: `NEW_HIGH`,
  `HIGHER_HIGHS_HIGHER_LOWS`, `RANGE_BREAKOUT`, and `BULL_FLAG` (a sharp
  prior rally — the pole — followed by a tight, shallow consolidation — the
  flag). This Stage is a thin adapter over `app.patterns`' detectors, not a
  second implementation — see *Pattern Engine* below.
- **Trade Planner** (`app/planner/trade_planner.py`) turns priced, scored
  candidates into `Trade` plans — entry (latest close), stop (`stop_pct`
  below entry), target (`reward_multiple` × risk above entry), and quantity
  sized from `account_equity` × `risk_pct_per_trade`. This is a plan/idea
  only — still no broker/order integration.

`ScanCandidate` (`app/core/schemas/scanner.py`) is the single object that
flows through every stage up to Trade Planner, accumulating `bars`, `price`,
`gap_pct`, `rvol`, `shares_float`, `shares_outstanding`, `market_cap`,
`catalyst`, `vwap`, `premarket_high`, `ema9`, `ema20`, `atr`,
`matched_criteria`, `patterns`, and `score` as it goes.

## Scoring

`ScoringEngine` combines everything into one composite score in **[0, 100]**
— a transparent, weighted point system (not a tuned/backtested model),
easy to re-weight via constructor args. Default weights sum to 100:

| Signal | Points | Reference |
|---|---|---|
| Gap % | 20 | full points at ±50% gap |
| RVOL | 20 | full points at 20x |
| Float | 15 | full at ≤10M shares, 0 at ≥50M |
| Market Cap | 10 | full at ≤$50M, 0 at ≥$500M |
| News catalyst | 10 | flat, if any catalyst tagged |
| Above VWAP | 10 | flat, if price > vwap |
| Patterns | up to 15 | 5 per matched pattern |

A component with missing data (e.g. float/market cap while those providers
are still stubs) contributes 0 rather than raising. `to_scan_results()`
materializes a scored, ranked `list[ScanCandidate]` into `ScanResult`
report-card snapshots for display/persistence.

## Trading Day Engine

Every session of the trading day has different rules. `MarketSession`
(`app/core/schemas/session.py`) enumerates them, and `TradingDayEngine`
(`app/core/trading_day.py`) resolves a point in time (US/Eastern) to one:

```
4:00-7:00 Early Premarket | 7:00-9:30 Main Premarket | 9:30-10:00 Opening Drive
10:00-11:00 Momentum Window | 11:00-13:00 Lunch | 13:00-15:30 Afternoon
15:30-16:00 Power Hour | else: Closed
```

Weekends are always `CLOSED`; US market holidays aren't accounted for yet.
`Strategy` (`app/strategy/base.py`) is the interface each trading strategy
implements to answer "can I trade now?":

```python
from app.core.trading_day import TradingDayEngine
from app.strategy import MomentumWindowStrategy

session = TradingDayEngine().get_session()
can_trade = MomentumWindowStrategy().can_trade(session)  # True only during
                                                          # Opening Drive / Momentum Window
```

`MomentumWindowStrategy` is an example only — real strategies (and wiring
this into the Trade Planner/pipeline) are a later sprint.

```python
from app.pipeline import build_momentum_pipeline

pipeline = build_momentum_pipeline()  # thresholds from ScannerSettings
trades = pipeline.run(["AAPL", "TSLA"])  # list[Trade]
```

## Confidence Engine

A scanner score alone doesn't say whether a trade is a good idea *right
now*, and doesn't say *why*. `app/confidence/`'s `ConfidenceEngine` replaces
the original geometric-mean, score-only `ConfidenceEngine`
(`app/engine/confidence_engine.py`, now removed) with an explainable one:
every point awarded is a `ConfidenceReason` (`{label, points}`), never a
black-box number, in the same spirit as `WatchlistScorer`'s `ScoreReason`.

`ConfidenceEngine.score()` takes four typed inputs and returns one
`ConfidenceResult`:

```python
from app.confidence import ConfidenceEngine

result = ConfidenceEngine().score(market_snapshot, indicator_snapshot, scan_result, strategy_match)
print(result.confidence, result.grade, result.reasons, result.warnings)
```

- **`MarketSnapshot`** — quotes across the tracked universe at a point in
  time, used for the market breadth warning.
- **`IndicatorSnapshot`** — the scored symbol's VWAP (from
  `app.indicators.IndicatorEngine`).
- **`ScanResult`** — the scanner's own report card: gap %, RVOL, float,
  price.
- **`StrategyMatch`** (`app/core/schemas/strategy.py`) — whether a
  `Strategy` matched this symbol right now, and its win rate. `win_rate` is
  `None` until Paper Trading/Backtester (Sprints 8/10) produce real
  per-strategy history — the same placeholder convention the old engine
  used, now on a typed field instead of a `score()` kwarg.

Every threshold and points value comes from `ConfidenceWeights`
(`app/confidence/weights.py`), itself resolved from `ConfidenceSettings`
(`settings.confidence`) by default — nothing is hardcoded in the rule
functions:

| Reason | Fires when | Points |
|---|---|---|
| `Gap > 30%` | `abs(scan_result.gap_pct)` exceeds `gap_threshold_pct` | `gap_points` |
| `RVOL > 8` | `scan_result.rvol` exceeds `rvol_threshold` | `rvol_points` |
| `Float < 10M` | `scan_result.shares_float` is under `float_max` | `float_points` |
| `Above VWAP` | current price is above VWAP (indicator snapshot, falling back to the scan result's) | `vwap_points` |
| `Matches {strategy}` | `strategy_match.matched` | `strategy_match_points` |
| `Win Rate > 60%` | `strategy_match.win_rate` exceeds `strategy_win_rate_threshold` | `strategy_win_rate_points` |

`score` is the plain sum of every fired reason's points (unclamped, for
debugging/tuning); `confidence` is `score` clamped to `[0, 100]`; `grade`
buckets `confidence` into A/B/C/D/F via configurable cutoffs
(`grade_a_min`, etc.). `warnings` are cautionary strings that add context
without a hidden point deduction — e.g. `"Weak Market Breadth"` (fewer than
`breadth_min_ratio` of the snapshot's quotes are advancing vs. their own
`previous_close`; a no-op until a live quote source populates that field),
`"No {strategy} Match"`, or `"Low Strategy Win Rate"`.

`momentumai scan --with-confidence` prints the score/confidence/grade and
fired reasons per survivor (warnings on the line below, if any). Like
`MarketRegimeEngine`/`ScoringEngine`/`PatternEngine`, this is a transparent
v1 heuristic with tunable constants, not a backtested model.

## Decision Engine

Every scanner survivor should produce one final, explainable decision — not
just a score or a confidence breakdown. `app/decision/`'s `DecisionEngine`
composes the outputs of the Scoring/Indicator/Strategy/Confidence Engines
into one `DecisionRecord` — an idea/plan, never an order:

```python
from app.decision import DecisionEngine

record = DecisionEngine().decide(scan_result, indicator_snapshot, strategy_match, confidence_result)
print(record.market_regime, record.entry, record.stop, record.targets)
```

`DecisionRecord` fields: `symbol`, `strategy` (the matched `StrategyMatch`'s
name), `confidence` (the `ConfidenceResult`'s clamped score), `market_regime`
(`RegimeType`), `entry`, `stop`, `targets` (`list[Target]`, each a `{label,
price, reward_multiple}` R-multiple level), `reasons`, `warnings`
(`list[str]`), `timestamp`.

`market_regime` is a lightweight heuristic over the `IndicatorSnapshot`
alone — EMA9/EMA20 alignment for trend (price above both, aligned upward ->
`BULL`; below both, aligned downward -> `BEAR`; otherwise `SIDEWAYS`) and
ATR/price ratio for `HIGH_VOLATILITY` — deliberately *not*
`MarketRegimeEngine`, which classifies a price *series* that isn't one of
this engine's inputs (`ScanResult`/`IndicatorSnapshot`/`StrategyMatch`/
`ConfidenceResult` carry point-in-time values only).

`entry`/`stop`/`targets` are left `None`/empty — this is a long-only
scanner, so the record still comes back, just without a plan — unless all
three gates in `DecisionSettings` (`settings.decision`) pass:

| Gate | Fails when | Warning |
|---|---|---|
| Price present | `scan_result.price is None` | `"No price available -- entry/stop/targets withheld"` |
| Confidence floor | `confidence.confidence < min_confidence_for_entry` | `"Confidence below {N} -- entry/stop/targets withheld"` |
| Not bearish | `market_regime is BEAR` | `"Bearish regime -- entry/stop/targets withheld (long-only)"` |

When the gates pass: `stop = entry * (1 - stop_pct)`, and `targets` is one
`Target` per `reward_multiples` (default `[1.0, 2.0, 3.0]` -> "1R"/"2R"/"3R"),
each `entry + multiple * (entry - stop)`. `HIGH_VOLATILITY` doesn't gate
entry, just adds a caution warning (stop/target distances may be
unreliable). `reasons`/`warnings` start as the input `ConfidenceResult`'s
own (already-explainable) `reasons`/`warnings`, plus a `"Bullish market
regime"` reason and any of this engine's own gate warnings.

`momentumai scan --with-decision` prints the regime/entry/stop/targets per
survivor (warnings on the line below, if any) — reuses the same
`ConfidenceResult` computed for `--with-confidence` internally, so both
flags can be combined. Like every other engine here, this is a transparent
v1 heuristic, not a backtested model — and produces plan ideas only, never
an order (no broker/execution integration).

## Position Sizing Engine

A `DecisionRecord`'s `entry`/`stop` says *where*; it doesn't say *how many
shares*. `app/risk/`'s `PositionSizer` answers that — a **per-trade** sizing
suggestion, never an order:

```python
from app.risk import PositionSizer
from app.risk.models import PositionSizeRequest

request = PositionSizeRequest(entry_price=5.40, stop_price=5.10, account_size=25_000.0, risk_pct=1.0)
result = PositionSizer().size(request)
print(result.shares, result.risk_per_share, result.total_risk, result.position_value)
# 833 0.3 249.9 4498.2
```

Two ways to size (`PositionSizeRequest.method`, a `SizingMethod`), validated
at construction so the wrong fields for a method fail fast:

- **`PERCENT_RISK`** (default) — needs `account_size` + `risk_pct` (a
  **percentage**, e.g. `1.0` means 1% — not a fraction like
  `ScannerSettings.trade_risk_pct_per_trade`). Risk budget =
  `account_size * (risk_pct / 100)`.
- **`FIXED_DOLLAR_RISK`** — needs `fixed_risk_amount` instead; risk budget
  is that amount directly.

Either way: `risk_per_share = entry_price - stop_price` (long-only, same
convention as `TradePlannerStage`/`DecisionEngine` — a stop at or above
entry yields `0` shares and a warning, not a short position), and the raw
share count is `floor(risk budget / risk_per_share)`. That raw count is
then capped by `RiskSettings` (`settings.risk`), both `None` (uncapped) by
default — whichever binds tighter wins, and a warning says which:

| Cap | Fires when | Warning |
|---|---|---|
| `max_shares` | raw share count exceeds it | `"Capped by max_shares ({N})"` |
| `max_position_value` | `shares * entry_price` exceeds it | `"Capped by max_position_value (${N})"` |

Unlike `ConfidenceEngine`/`DecisionEngine`, `app.risk` is a self-contained
leaf package (like `app.regime`) — `PositionSizer` never imports
`app.config`, so a caller resolves `get_settings().risk` and passes it in
explicitly rather than the class reaching out for it itself.
`momentumai size-position --account-size 25000 --entry 5.40 --stop 5.10
--risk-pct 1.0` prints the breakdown above. No broker integration, no order
execution — a sizing suggestion only, and (per Sprint 7 in the roadmap)
only per-trade: portfolio-wide exposure limits are still unbuilt
(`app/engine/risk_engine.py`).

## Trade Journal

Every `DecisionRecord` should leave a record of itself — not just print to
the terminal and disappear. `app/journal/`'s `TradeJournal` is an
append-only archive: `record()` is the entry point every `DecisionRecord`
should be passed through, and `momentumai scan --with-decision` does this
**automatically** — every survivor it decides on gets journaled, no extra
flag needed:

```python
from app.journal import TradeJournal

journal = TradeJournal()
entry = journal.record(decision_record, confidence_result, indicator_snapshot)
journal.save("data/journal.jsonl")
```

`record()` takes the three objects a `DecisionRecord` alone doesn't fully
carry forward — the `ConfidenceResult` (for its unclamped `score`, since
`DecisionRecord` only keeps the clamped `confidence`) and the
`IndicatorSnapshot` that produced it — and returns one typed `JournalEntry`:
`timestamp`, `ticker`, `score`, `confidence`, `strategy`, `market_regime`,
`entry`, `stop`, `targets`, `indicators`, `reasons`, `warnings`, and a
`status` (`PLANNED`/`NO_TRADE`, derived automatically from whether
`decision.entry` is set) — a full history, not just latest state, so a
`NO_TRADE` entry is as much a record as a `PLANNED` one (it says *why* a
symbol didn't get a plan).

`TradeJournal` supports exactly the four operations the journal needs:

- **`save(path)`** / **`load(path)`** — persist to/from a JSON Lines file
  (one `JournalEntry` per line, via Pydantic's own `model_dump_json`/
  `model_validate_json` — never a raw dict), so a journal survives a
  process restart. `scan --with-decision --journal-path <file>` loads any
  existing file first, journals the new run's decisions, then saves —
  each run appends to the same running history (default path:
  `data/journal.jsonl`).
- **`search(...)`** — filter by `ticker`, `status`, `market_regime`,
  `strategy`, and/or `min_confidence` (any combination; unset ones are
  ignored).
- **`statistics()`** — aggregate counts/averages over the whole journal
  (or a `search()` subset) into one `JournalStatistics`: `total_entries`,
  `planned_count`/`no_trade_count`, `average_confidence`/`average_score`,
  and `regime_counts`/`strategy_counts` (typed dicts, same convention as
  `RegimeResult.metrics`).

`momentumai journal-stats --journal-path data/journal.jsonl [--ticker AAPL]`
prints the aggregate breakdown. No broker/order integration or execution of
any kind — this only records *decisions made*, not outcomes (there's no
realized P&L to aggregate until Paper Trading/Backtester, Sprints 8/10,
exist).

**Sprint 6** added a second, parallel archive to the same `TradeJournal`:
`record_strategy_evaluation(evaluations, context) -> StrategyJournalEntry`
journals one ranked `StrategyEngine.evaluate()` round — selected strategy,
every rejected strategy, the full ranking, reasons/warnings (each prefixed
`[strategy_name]`), the research profile, and the pattern matches
considered. `all_strategy_entries()`/`save_strategy_entries(path)`/
`load_strategy_entries(path)` mirror the `JournalEntry` operations above,
kept as their own JSON Lines file rather than mixed into `journal.jsonl` —
see *Strategy Evaluation Engine* below. `app/journal/analytics.py` also adds
five typed, **uncomputed** placeholder models (`StrategyStatistics`,
`StrategyPerformance`, `StrategyComparison`, `ProfileComparison`,
`PatternPerformance`) preparing shapes for a future analytics sprint — no
`compute_*()` function exists for them yet, the same "shape now, math later"
convention `JournalStatistics`/`compute_statistics` already established.

## Pattern Engine

Sprint 5 ("Research Engine Foundation") began the quantitative research
phase with a plugin architecture for chart patterns, in `app/patterns/`.
A follow-on architecture-refinement round then **consolidated** it with the
scanner's own, separate pattern tagging — `app.patterns` is now the single
pattern-detection implementation in the codebase (see docs/ROADMAP.md's
Pattern Subsystem Consolidation section). `PatternEngine` doesn't know what
a `Strategy` is and doesn't gate on confidence; it just evaluates whatever
`PatternDetector`s are registered in a `PatternRegistry` against a
`PatternContext`:

```python
from app.patterns import PatternEngine, PatternContext

context = PatternContext(symbol="AAPL", bars=bars, price=11.4, indicators=indicators, timestamp=now)
matches = PatternEngine().evaluate(context)  # list[PatternMatch]
```

- **`PatternContext`** (`context.py`) — everything a detector needs: `bars`,
  `intraday_bars`, `price`, and a pre-computed `indicators`
  (`IndicatorSnapshot`). Depends only on `app.core` — never `app.scanner` —
  so patterns stay a leaf package (see *Architecture*); detectors read
  `context.indicators.vwap`/`.opening_range`/etc. rather than recomputing
  them.
- **`PatternMatch`** (`models.py`) — a detector's explainable verdict:
  `pattern_name`, `confidence` (0-100), `reasons`, `warnings`, `timestamp`.
  Returned only when a pattern actually fires.
- **`PatternRegistry`** (`registry.py`) — `register()`/`unregister()`/
  `get()`/`all()`/`evaluate()`. Patterns are loaded through registration,
  not hardcoded conditionals — adding a 12th detector means one line in
  `build_pattern_registry()`, never touching `PatternEngine` itself.
- **Full pattern library** (11 detectors, each its own file, each a
  documented v1 heuristic — not tuned/backtested): `NewHighDetector`,
  `HigherHighsHigherLowsDetector`, `RangeBreakoutDetector`,
  `BullFlagDetector` (consolidated in from the scanner's original
  implementation), plus `OpeningRangeBreakoutDetector`, `VwapBounceDetector`,
  `GapAndGoDetector`, `EmaPullbackDetector`, `HighTightFlagDetector`,
  `FlatTopBreakoutDetector`, `AbcdDetector` (Sprint 5's original research
  library). Every threshold comes from `PatternSettings` (`settings.patterns`)
  — nothing hardcoded.

`app.scanner.pattern_engine.PatternTaggingStage` (renamed from
`PatternEngine` when this consolidation happened) is a thin adapter for the
scanner pipeline — it builds a `PatternContext` from `candidate.bars`,
evaluates the four detectors with a `PatternType` equivalent
(`new_high`/`higher_highs_higher_lows`/`range_breakout`/`bull_flag`), and
translates the result back into `ScanCandidate.patterns`. It's a caller of
`app.patterns`, not a second implementation — `app.patterns` still depends
only on `app.core`/`app.config`, never on `app.scanner`, even though
`app.scanner` now depends on it. The other 7 detectors remain research-only
for now: several need `indicators`/`intraday_bars` this Stage doesn't build,
and none has a `ScanCandidate.patterns`-typed slot to land in yet.

## Trade Planner

`app/trade_planner/`'s `TradePlanner` synthesizes a `DecisionRecord` with
pattern/confidence/risk context into one final `TradePlan` — an idea, never
an order:

```python
from app.trade_planner import TradePlanner

plan = TradePlanner().plan(decision, pattern_match, confidence, risk_settings)
print(plan.suggested_entry, plan.suggested_stop, plan.target_1, plan.target_2, plan.expected_r)
```

It doesn't recompute entry/stop/targets — those come straight from the
`DecisionRecord` (already gated by `DecisionEngine`). Its own job is
narrower: express `target_2`'s reward multiple as `expected_r`, and compose
a human-readable `rationale` from the `DecisionRecord`'s reasons/warnings,
the `PatternMatch` (if one fired), and whether `RiskSettings` caps are
configured. A withheld (`NO_TRADE`) `DecisionRecord` yields a `TradePlan`
with every level `None` and a `rationale` explaining why, same graceful
degradation as `DecisionEngine` itself.

## Feature Attribution & Feature Vectors

Also part of Sprint 5, in `app/research/` — two structured, explainable
outputs built entirely from already-computed results, never duplicating a
threshold or score `ConfidenceEngine`/`DecisionEngine`/`PatternEngine`
already computed:

- **`FeatureAttribution`** (`feature_attribution.py`) — replaces "Confidence
  = 92" with eight named, individually explained `FeatureContribution`s
  (`Gap`, `Relative Volume`, `Float`, `VWAP`, `EMA Alignment`,
  `Market Regime`, `News`, `Pattern`). Four of them (`Gap`/`Relative
  Volume`/`Float`/`VWAP`) pull their `contribution` straight from the
  matching `ConfidenceReason.points`; `Pattern` pulls from
  `PatternMatch.confidence`. The rest aren't part of today's confidence
  scoring math (see `docs/CORE_SPEC.md`'s Decision Pipeline section), so
  they report `contribution=0.0` with a purely informational
  `explanation` rather than an invented number.

  ```python
  from app.research import build_feature_attribution

  attribution = build_feature_attribution(scan_result, indicators, confidence, decision, pattern_match=pattern_match)
  for c in attribution.contributions:
      print(c.feature.value, c.contribution, "-", c.explanation)
  ```

- **`FeatureVector`** (`feature_vector.py`) — the market state behind one
  decision, captured as one typed record (`gap_percent`, `relative_volume`,
  `shares_float`, `price`, `vwap_distance_pct`, `ema_alignment`,
  `market_regime`, `pattern`, `confidence`, `score`). **Not training data**
  — a structured research dataset, for questions like "how often does
  `ema_alignment=True` coincide with a `PLANNED` decision?" without
  re-deriving it from raw provider data.

  ```python
  from app.research import build_feature_vector

  vector = build_feature_vector(scan_result, indicators, decision, confidence, pattern_match=pattern_match)
  ```

Neither function changes `DecisionEngine`/`TradePlanner`'s responsibilities
— both are separate, additive functions run *after* the engines they read
from, not methods on those engines.

**Sprint 6** extended `Feature` with three more members — `Confidence`,
`Research Profile`, `Trade Planner` — reused (not duplicated into a parallel
enum) by `app.strategy.attribution.build_strategy_attribution()`; see
*Strategy Evaluation Engine* below.

## Strategy Evaluation Engine

`app/strategy/`'s Sprint 6 addition answers a different question than
`DecisionEngine`: not "should we trade this symbol at all," but *"given that
we might, which of five known trade-setup archetypes best fits what's
actually happening here?"* It's kept in the same package as Sprint 2's
`Strategy`/`MomentumWindowStrategy` but in entirely separate files — see
*Architecture* above for why that split matters, not just where the code
lives.

```python
from app.strategy.context import StrategyContext
from app.strategy.engine import StrategyEngine

context = StrategyContext(
    decision=decision, pattern_matches=pattern_matches, confidence=confidence,
    market_regime=decision.market_regime, research_profile=profile, timestamp=now,
)
ranked = StrategyEngine().evaluate(context)  # list[StrategyEvaluation], best first
print(ranked[0].strategy_name, ranked[0].suitability, ranked[0].trade_plan)
```

- **`StrategyContext`** (`context.py`) — bundles everything a strategy needs:
  the `DecisionRecord`, the `list[PatternMatch]` a `PatternEngine` already
  produced, the `ConfidenceResult`, the `RegimeType`, and the
  `ResearchProfile` that screened the candidate in (informational only —
  see below). Also carries a defaulted `RiskSettings`, since every
  strategy's `trade_plan()` calls the existing `TradePlanner`, which
  requires one.
- **`TradingStrategy`** (`trading_strategy.py`) — the plugin interface:
  `name()`, `required_patterns()`, `required_market_regime()`,
  `required_profile()`, `supports(patterns)`, `evaluate(context)`,
  `trade_plan(context)`. `SinglePatternStrategy`, in the same file, is a
  shared base for the common case (one strategy, one pattern) — all five
  shipped strategies subclass it, setting three class attributes rather
  than reimplementing the same logic five times.
- **The initial library** (each its own file): `GapAndGoStrategy`,
  `BullFlagStrategy`, `VwapBounceStrategy`, `OrbStrategy`,
  `EmaPullbackStrategy` — each tied to exactly one `PatternMatch.pattern_name`,
  never re-implementing detection. Every one currently reports
  `required_market_regime() == RegimeType.BULL`, a documented placeholder
  (see docs/ROADMAP.md's Strategy Evaluation Engine Engineering Review), not
  a tuned/backtested rule.
- **`StrategyRegistry`** (`registry.py`) — `register()`/`unregister()`/
  `get()`/`list()`/`evaluate()`, mirroring `PatternRegistry`'s exact
  convention (`list()` instead of `all()` is the one deliberate naming
  difference). `evaluate(context)` runs `supports()` as a filter first — a
  strategy whose pattern never fired is excluded entirely, not scored zero
  — then evaluates only the ones that matched.
- **`StrategyEngine`** (`engine.py`) — sorts `StrategyRegistry.evaluate()`'s
  unranked output by `suitability` → `confidence` → risk-adjusted quality
  (`trade_plan.expected_r`, `-1` if no trade plan) → `strategy_name`,
  descending except the last. Every key is a plain field on
  `StrategyEvaluation` — "why did X outrank Y" is answerable by reading
  three numbers, never a hidden composite score.
- **`StrategyEvaluation`** (`models.py`) — the explainable output:
  `strategy_name`, `confidence` (passed through from `ConfidenceResult`,
  never recomputed), `suitability`, `reasons`, `warnings`, `trade_plan`
  (`TradePlan | None`), `timestamp`.
- **`build_strategy_attribution()`** (`attribution.py`) — extends `app.research`'s
  `FeatureAttribution` (see above) rather than a parallel structure,
  covering Pattern/Confidence/Research Profile/Market Regime/Trade Planner
  contributions for one `StrategyEvaluation`.

**`required_profile()` is informational only, never a gate.** A strategy can
report which `ResearchProfile.name` it was designed around, but neither
`StrategyRegistry` nor `StrategyEngine` filter or rank on it — gating
suitability on a profile would turn Research Profiles into a trading-style
endorsement, contradicting their whole "configuration only" premise (see
*Research Profiles* above). No CLI wiring yet — `StrategyEngine` isn't
called from `momentumai scan --with-decision` — the same "built, tested,
not yet CLI-integrated" status Sprint 5's `app.trade_planner`/`app.research`
had before *Research Profiles* wired `--profile` in.

## Watchlist Engine

The scanner finds candidates; the watchlist (`app/watchlist/`) tracks them
live through the rest of the day. Everything returns typed Pydantic
objects, not dicts — `WatchlistEntry` bundles a `StockQuote`,
`WatchlistIndicators`, a score, and `list[ScoreReason]` (each an explicit
`{label, points}`, not a black-box number) into one structured object,
`Alert` likewise (and carries the firing entry's own `reasons`, so an alert
says not just *that* a stock became a candidate but *why*).

- **`QuoteCache`** (`quote_cache.py`) — thread-safe (a single lock guards
  every read/write). `get_quote()` is the fetch-or-cache workflow: cached
  if within a TTL (default 5s), else fetched and derived from the latest
  intraday bar (falling back to the latest daily bar) rather than
  requiring a new `MarketDataProvider` method. `update()`/`get()`/
  `all_quotes()` are a lower-level, provider-agnostic interface for
  directly seeding or reading the cache without triggering a fetch.
- **`WatchlistScorer`** (`scoring.py`) — an explainable score: every point
  awarded comes with a `ScoreReason` ("Above EMA9 (+35)", "EMA9 above EMA20
  \(bullish alignment\) (+30)", ...). Weights come from `ScannerSettings`
  (`watchlist_above_ema9_points` etc.) via `build_watchlist_manager()` —
  not hardcoded. Default weights sum to 100.
- **`rank_candidates()`** (`candidate.py`) — sorts entries by score,
  highest first; `WatchlistManager.refresh()` always returns ranked entries.
- **`WatchlistHistory`** (`history.py`) — an in-memory, per-symbol record of
  every entry seen, oldest first (`for_symbol()`/`latest()`). Opt in by
  passing `history=` to `WatchlistManager`/`build_watchlist_manager()`.
- **`AlertRule`/`AlertEngine`** (`alerts.py`) — a rule-based *framework*,
  not delivery: `ScoreThresholdRule`, `BullishAlignmentRule`, and
  `TradableWindowRule` (fires when a configured `Strategy` now allows
  trading, reusing `TradingDayEngine`) ship as examples. Sending a
  triggered `Alert` somewhere (Discord, email, a dashboard) is separate,
  not-yet-built (see the Event Bus note in the roadmap).
- **`WatchlistManager`/`build_watchlist_manager()`** (`manager.py`) — ties
  it together: `add_symbol`/`remove_symbol`, `refresh()` (fresh quote +
  the scanner's own `IndicatorEngine`, reused, not duplicated + score +
  reasons + optional `can_trade` if a `Strategy` is configured, ranked,
  optionally recorded into `history`), and `get_alerts()`. Prefer
  `build_watchlist_manager()` over the class directly — it resolves
  `WatchlistScorer`'s weights from config the same way
  `build_scan_stages()` does for the scanner. The market data provider
  stays abstract (injected `MarketDataProvider`) — no broker/live-order
  integration required.

```python
from app.providers.implementations.yahoo import YahooMarketDataProvider
from app.watchlist import AlertEngine, ScoreThresholdRule, build_watchlist_manager

manager = build_watchlist_manager(
    YahooMarketDataProvider(),
    alert_engine=AlertEngine(rules=[ScoreThresholdRule(threshold=70.0)]),
)
manager.add_symbol("AAPL")
entries = manager.refresh()       # list[WatchlistEntry], ranked by score
alerts = manager.get_alerts()     # list[Alert]
```

`momentumai watchlist --symbols AAPL,TSLA --score-threshold 70
--with-indicators` prints a ranked report card, any triggered alerts, and
(with the flag) a full indicator snapshot per symbol. `favorites.py`
remains a placeholder — favoriting wasn't part of this sprint.

## Indicators

`app/scanner/indicators.py`'s `IndicatorEngine` (EMA9/EMA20/ATR) and VWAP/
RVOL (originally inline in `MarketDataStage`/`RVOLFilter`) stayed where
they were rather than being fragmented into a new package — but VWAP/RVOL
were extracted into reusable functions (`app/core/indicator_math.py`:
`compute_vwap`, `compute_premarket_high`, `compute_rvol`), a
behavior-preserving refactor (existing tests unchanged) that let a second
consumer reuse them without duplicating the logic. `app/indicators/` holds
what's genuinely new:

- **`compute_opening_range()`** (`opening_range.py`) — the high/low of the
  first N minutes of the regular session (default 5, from 9:30 ET), plus
  `is_opening_range_breakout()`/`is_opening_range_breakdown()` helpers.
- **`compute_support_resistance()`** (`support_resistance.py`) — the
  lowest low / highest high over a trailing lookback window (default 20
  bars). A simple, transparent v1 heuristic, like the scanner's other
  engines — not backtested.
- **`IndicatorEngine`** (`engine.py`) — composes all five into one typed
  `IndicatorSnapshot` (`symbol`, `ema9`, `ema20`, `atr`, `vwap`, `rvol`,
  `opening_range`, `support_resistance`, `timestamp`). Note: this is a
  *different* class from `app.scanner.indicators.IndicatorEngine` — same
  name, deliberately, in two different packages; the scanner's stays the
  live one wired into the pipeline, this one is the standalone composer.

```python
from app.indicators import IndicatorEngine
from app.providers.implementations.yahoo import YahooMarketDataProvider

snapshot = IndicatorEngine(YahooMarketDataProvider()).snapshot("AAPL")
```

## Run tests

```bash
poetry run pytest
```

## Lint & format

Ruff handles both linting and formatting (used in place of Black — Ruff's
formatter is Black-compatible, so it's one tool instead of two):

```bash
poetry run ruff check .              # lint
poetry run ruff check --fix .        # lint, auto-fixing what's fixable
poetry run ruff format .             # format
poetry run ruff format --check .     # format check only, no changes
```

mypy is intentionally not wired in yet.

## Pre-commit hooks

Ruff (lint + format) and basic hygiene checks (trailing whitespace,
end-of-file, merge conflict markers, large files) run automatically on
`git commit` via [pre-commit](https://pre-commit.com/)
(`.pre-commit-config.yaml`):

```bash
poetry run pre-commit install    # one-time setup — installs the git hook
poetry run pre-commit run --all-files   # run against the whole repo on demand
```

## CI

Two modular GitHub Actions workflows (`.github/workflows/`) run on every
pull request and every push to `develop`/`main`:

- **`tests.yml`** — `poetry run pytest`.
- **`lint.yml`** — `poetry run ruff check .` and `poetry run ruff format --check .`.

Kept as two separate workflows rather than one combined job so a lint
failure and a test failure show up as distinct, independently re-runnable
checks in the PR UI instead of one opaque "CI failed."

## Contributing

MomentumAI follows a `main` (stable/released) + `develop` (integration) +
`feature/*`/`hotfix/*`/`release/*` branch model, with CI-gated PRs and a
tagged release process. The full engineering handbook — dev environment
setup, coding standards, testing requirements, branch naming, commit
message style, the PR checklist, and the release process in detail — lives
in [CONTRIBUTING.md](CONTRIBUTING.md).
