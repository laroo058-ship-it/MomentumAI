# MomentumAI

AI-assisted momentum trading research and paper trading platform.

See [docs/ROADMAP.md](docs/ROADMAP.md) for the sprint-by-sprint product
backlog — every coding session starts there.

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
                Trading Day Engine
  database/   - SQLAlchemy engine/session (Database), declarative Base, ORM models
  regime/     - Market Regime Engine: classification logic
  providers/  - external data provider interfaces (market data, news, float, calendar)
  scanner/    - scan stages: market data, universe, filters, indicators, patterns, scoring
  planner/    - Trade Planner: turns scored candidates into trade plans
  strategy/   - Strategy interface: can_trade(session) -> bool, plus an example strategy
  pipeline.py - composes the full Market Data -> Trade Planner chain
  main.py     - Typer CLI entrypoint
tests/        - unit tests (pytest)
data/logs/    - application log files (rotated)
```

Other top-level packages (`dashboard/`, `paper/`, `risk/`, `utils/`) are
placeholders reserved for later sprints.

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
Indicator Engine periods, Pattern Engine thresholds, and Trade Planner risk
params. None of it is hardcoded in the pipeline code; `build_scan_stages()`
and `build_momentum_pipeline()` always resolve from `get_settings().scanner`
unless you pass a `settings=` override. Nested env vars use a double
underscore: `MOMENTUMAI_SCANNER__PRICE_MIN=2.5`. To override just one or two
values without touching the environment, copy the settings object:

```python
from app.config.settings import get_settings

scanner_settings = get_settings().scanner.model_copy(update={"price_min": 2.0})
```

## CLI usage

```bash
poetry run momentumai show-config
poetry run momentumai init-db
poetry run momentumai classify AAPL --prices 100,101,99,103,105
poetry run momentumai scan --symbols AAPL,TSLA,LTRY --min-price 1 --max-price 20
```

## Market Regime Engine

`MarketRegimeEngine.classify()` takes a `RegimeInput` (symbol + price series)
and returns a `RegimeResult` (`RegimeType.BULL/BEAR/SIDEWAYS/HIGH_VOLATILITY`
with a confidence score and metrics). Classification is a pure function of
the price series — no data ingestion or broker connectivity is involved.

## Providers

`app/providers/` defines the external data boundary as typed interfaces
(`MarketDataProvider`, `NewsProvider`, `FloatDataProvider`, `CalendarProvider`),
each returning frozen Pydantic models:

- `market_data.py` — `YFinanceMarketDataProvider` is a real implementation
  backed by `yfinance`, returning daily `PriceBar` history
  (`get_price_history`) and today's intraday `IntradayBar`s including
  premarket (`get_intraday_bars`, `prepost=True`). `closing_prices()` adapts
  daily history for `MarketRegimeEngine`/`RegimeInput`.
- `news.py`, `float_data.py`, `calendar.py` — interfaces only for now, each
  with a `Null*Provider` that raises `NotImplementedError`. No data source
  has been chosen yet; swap in a real implementation behind the same
  interface when one is.

`app/core/schemas/` holds every domain model as the innermost layer
(providers/scanner/planner depend on it, not the other way around):
`PriceBar`/`IntradayBar` (bar data), `StockQuote` (a single point-in-time
quote), `MarketSnapshot` (multiple quotes at a point in time, tagged with a
`MarketSession`), `ScanCandidate`/`ScanResult`, `NewsItem`, `Trade`,
`RegimeInput`/`RegimeResult`. `StockQuote`/`MarketSnapshot` aren't wired
into any provider or pipeline stage yet — they're typed and ready for when
a live quote source is chosen.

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
- **Pattern Engine** (`app/scanner/pattern_engine.py`) tags candidates with
  deterministic chart patterns: `NEW_HIGH`, `HIGHER_HIGHS_HIGHER_LOWS`,
  `RANGE_BREAKOUT`, and `BULL_FLAG` (a sharp prior rally — the pole — followed
  by a tight, shallow consolidation — the flag).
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

## Run tests

```bash
poetry run pytest
```

## Lint

```bash
poetry run ruff check .
```
