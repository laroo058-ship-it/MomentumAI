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
| 3 | Market Data | ⬜ Not started |
| 4 | News | ⬜ Not started |
| 5 | Scoring | ⬜ Not started |
| 6 | Pattern Recognition | ⬜ Not started |
| 7 | Risk Manager | ⬜ Not started |
| 8 | Paper Trading | ⬜ Not started |
| 9 | Dashboard | ⬜ Not started |
| 10 | Backtester | ⬜ Not started |
| 11 | Analytics | ⬜ Not started |
| 12 | AI Trade Coach | ⬜ Not started |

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
- `app/providers/`: abstract interfaces for market data, news, float data, calendar. `YFinanceMarketDataProvider` is the one live implementation; news/float/calendar are `Null*Provider` stubs (no data source chosen yet)
- Scanner pipeline (`app/scanner/`): Market Data → Universe Builder → Price → Gap → RVOL → Float → Market Cap → News → Scoring → Indicator Engine → Pattern Engine
- `ScoringEngine`: weighted 0–100 composite score
- `IndicatorEngine`: EMA9, EMA20, ATR
- `PatternEngine`: New High, Higher-Highs/Higher-Lows, Range Breakout, Bull Flag
- Trade Planner (`app/planner/`): entry/stop/target/size `Trade` plans from scored candidates (still no broker integration)
- Trading Day Engine (`app/core/trading_day.py`): market session clock + `Strategy.can_trade()` interface (`app/strategy/`)
- `ScannerSettings`: every threshold/weight config-driven, nothing hardcoded
- Typed models: `ScanCandidate`, `ScanResult`, `PriceBar`/`IntradayBar`, `StockQuote`, `MarketSnapshot`, `NewsItem`, `Trade`
- Full unit test coverage

## Sprint 3 — Market Data

*Scope not yet defined.* Likely extends `app/providers/market_data.py` /
`StockQuote` / `MarketSnapshot` beyond today's daily+intraday bars — e.g.
wiring a live quote/snapshot source, or a second data source.

## Sprint 4 — News

*Scope not yet defined.* Likely replaces `NullNewsProvider`
(`app/providers/news.py`) with a real news source, building on the existing
`NewsItem` model and the catalyst-keyword tagging already in `NewsFilter`.

## Sprint 5 — Scoring

*Scope not yet defined.* Likely refines/tunes `ScoringEngine`
(`app/scanner/scoring.py`) beyond the current v1 weighted-point heuristic.

## Sprint 6 — Pattern Recognition

*Scope not yet defined.* Likely extends `PatternEngine`
(`app/scanner/pattern_engine.py`) with more chart patterns beyond today's
four (New High, Higher-Highs/Higher-Lows, Range Breakout, Bull Flag).

## Sprint 7 — Risk Manager

*Scope not yet defined.* Maps to the existing `app/risk/` placeholder
package.

## Sprint 8 — Paper Trading

*Scope not yet defined.* Maps to the existing `app/paper/` placeholder
package. Still not broker/live-order integration.

## Sprint 9 — Dashboard

*Scope not yet defined.* Maps to the existing `app/dashboard/` placeholder
package.

## Sprint 10 — Backtester

*Scope not yet defined.* No placeholder package exists yet.

## Sprint 11 — Analytics

*Scope not yet defined.* No placeholder package exists yet.

## Sprint 12 — AI Trade Coach

*Scope not yet defined.* No placeholder package exists yet.
