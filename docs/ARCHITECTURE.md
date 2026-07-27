# MomentumAI Architecture

This document is the **data-flow view** of MomentumAI: how a request actually moves
through the system, end to end, and where Research Profiles fit into that flow. For
the **contract view** — package responsibilities, dependency rules, public APIs, and
the philosophy behind configuration/testing/replay — see
[docs/CORE_SPEC.md](CORE_SPEC.md), frozen as of Sprint 5, amended for Sprint 6. This
document should stay consistent with that one; if they disagree, CORE_SPEC.md is
authoritative.

## Package Dependency Graph

See README's *Architecture* section for the full Mermaid diagram (generated from the
actual parsed `import` graph, not hand-drawn) and the one documented layering
exception (`app.indicators`/`app.watchlist` reusing `app.scanner.indicators`). The
short version: `app.config` → `app.core` → leaf domain packages (`app.providers`,
`app.regime`, `app.strategy`, `app.planner`, `app.risk`, `app.patterns`) → `app.scanner`
→ `app.indicators`/`app.watchlist` → `app.confidence` → `app.decision` →
`app.trade_planner`/`app.research` → `app.strategy` (again — Sprint 6's Strategy
Evaluation Engine, a second, much higher tier of the same package; see below) →
`app.journal` → composition roots (`app.pipeline`, `app.main`).
`app.scanner → app.patterns` is a real edge (the scanner's pattern tagging delegates to
it) but not a layering exception -- `app.patterns` is a leaf specifically so packages
above it can depend on it safely.

**`app.strategy` sits at two tiers, deliberately.** Sprint 2's `Strategy`/
`MomentumWindowStrategy` (`app/strategy/base.py`) is the true leaf named above --
depends only on `app.core`. Sprint 6's `TradingStrategy`/`StrategyEngine`
(`app/strategy/trading_strategy.py`/`.engine`/`.registry`/`.context`/`.models`/
`.attribution`, plus the five concrete strategies) is a much higher tier, depending on
`app.confidence`/`app.decision`/`app.patterns`/`app.trade_planner`/`app.research`.
They're kept in separate files specifically so `app/strategy/__init__.py` can go on
re-exporting only the Sprint 2 names -- existing low-tier consumers
(`app.watchlist`, `app.main`) never transitively pull in Sprint 6's much heavier
dependency chain just by importing `MomentumWindowStrategy`. `app.journal` now depends
on `app.strategy` too (`TradeJournal.record_strategy_evaluation()` needs
`StrategyEvaluation`), which is why it moved below `app.strategy` in the tier list
above -- it used to be a sibling of `app.trade_planner`/`app.research`.

## The Research Pipeline, End to End

```
                         ┌─────────────────────┐
                         │  ResearchProfile     │  (optional — "default" = no-op)
                         │  app.config.profiles │
                         └──────────┬───────────┘
                                    │ apply_profile()
                                    ▼
symbols  ──────────▶  ScannerSettings (resolved)
                                    │
                                    ▼
                    ┌───────────────────────────────┐
                    │  app.scanner (Pipeline/Stage)  │
                    │  Market Data → Universe →      │
                    │  Price → Gap → RVOL → Float →  │
                    │  Market Cap → News → Scoring → │
                    │  Indicators → Patterns*        │
                    └───────────────┬───────────────┘
                    * PatternTaggingStage -- an adapter over app.patterns
                      (the same engine/detectors as the PatternContext
                      branch below), not a separate implementation.
                                    │
                                    ▼
                         ScanResult + IndicatorSnapshot
                                    │
                     ┌──────────────┼──────────────┐
                     ▼              ▼              ▼
              ConfidenceEngine  StrategyMatch  PatternContext
              (app.confidence)  (app.strategy)  (app.patterns)
                     │                               │
                     ▼                               ▼
              ConfidenceResult              list[PatternMatch]
                     │                               │
                     └───────────────┬───────────────┘
                                     ▼
                            DecisionEngine.decide()
                              (app.decision)
                                     │
                                     ▼
                              DecisionRecord
                     ┌───────────────┼───────────────┬───────────────────┐
                     ▼               ▼               ▼                   ▼
             TradePlanner    TradeJournal.record()   app.research   StrategyEngine.evaluate(context)
             (app.trade_planner)  (app.journal)   (FeatureAttribution,   (app.strategy, Sprint 6)
                     │               │              FeatureVector)             │
                     ▼               ▼                                         ▼
               TradePlan      JournalEntry (persisted)              list[StrategyEvaluation]
                     ▲                                                          │
                     └──────── each evaluation's own trade_plan() ─────────────┘
                                (reuses this same TradePlanner, not a copy)
                                                                                 │
                                                                                 ▼
                                                     TradeJournal.record_strategy_evaluation()
                                                                                 │
                                                                                 ▼
                                                     StrategyJournalEntry (persisted, separate
                                                             from JournalEntry above)
```

`StrategyEngine.evaluate()`'s own input, `StrategyContext`, bundles `DecisionRecord`
together with `list[PatternMatch]` (the same `PatternContext` branch's output),
`ConfidenceResult`, `RegimeType`, and `ResearchProfile` — it is not derivable from
`DecisionRecord` alone, which is why it's drawn as its own box fed by the same
`DecisionRecord` rather than a sub-step of `TradePlanner`/`app.research`.

Properties this diagram is meant to make visible at a glance:

- **A `ResearchProfile` only ever touches the very first box** (`ScannerSettings`,
  before the scanner pipeline runs). Nothing past that point — not `PatternEngine`,
  not `DecisionEngine`, not `TradePlanner`, not `StrategyEngine` — has any notion that
  a profile was involved. This is deliberate: it's what lets every downstream engine
  stay deterministic and replay-compatible *regardless of which profile produced the
  `ScannerSettings` it received* (see CORE_SPEC.md's Replay Philosophy).
  `StrategyContext.research_profile` carries the profile's *name* forward purely for
  explainability (`TradingStrategy.required_profile()`/`build_strategy_attribution()`)
  — never as a branch a strategy's suitability logic reads.
- **`PatternContext` is built independently of `ConfidenceResult`/`DecisionRecord`**
  (both branch directly off `ScanResult`/`IndicatorSnapshot`) — `PatternMatch` is an
  input `DecisionEngine`/`TradePlanner`/`app.research`/`StrategyEngine` each *consume*,
  not something derived from confidence or decision math. This is why `PatternEngine`
  doesn't know what a `Strategy`, a `TradingStrategy`, or a `DecisionRecord` is.
- **`app.trade_planner`/`app.journal`/`app.research`/`app.strategy` are four
  consumers of the same `DecisionRecord`**, not a chain — none of them changes what
  `DecisionEngine` already decided. `app.strategy` isn't fully independent of
  `app.trade_planner` the way the other three are, though: each `StrategyEvaluation`'s
  `trade_plan` is produced by calling the *same* `TradePlanner` shown in the first
  branch, not a second implementation — see the note under the diagram above.
- **The scanner's own "Patterns" stage and the `PatternContext` branch above are the
  same `app.patterns.PatternEngine`**, called twice, not two implementations.
  `PatternTaggingStage` (inside the `app.scanner` box) runs a 4-detector subset
  (`new_high`/`higher_highs_higher_lows`/`range_breakout`/`bull_flag` — the ones with
  a `PatternType` equivalent) earlier in the pipeline, well before `ConfidenceEngine`
  ever runs; the `PatternContext` branch runs the full 11-detector library later, for
  the Decision Pipeline / `app.research`. See docs/ROADMAP.md's Pattern Subsystem
  Consolidation section for why this used to be two implementations and isn't anymore.
- **`StrategyEngine` runs after `DecisionEngine`, not before it.** Sprint 6 was
  originally scoped around an illustrative diagram reading "Pattern Engine → Strategy
  Engine → Trade Planner → Decision Engine → Journal." That ordering doesn't match
  `StrategyContext`'s own required fields, which bundle a `DecisionRecord` — so a
  `DecisionRecord` must exist first. This diagram reflects the corrected, technically
  consistent order; see docs/ROADMAP.md's Sprint 6 Engineering Review for why.

## Where Research Profiles Fit

A `ResearchProfile` (`app.config.profiles`) answers one question: *"what if the
scanner's universe filter were different?"* — without touching a single line of engine
code. Concretely:

1. `build_profile_registry()` loads the built-in `default` profile (a no-op) plus
   whatever `app/config/research_profiles.yaml` defines (`aggressive`, `conservative`,
   `small_cap`, `large_cap` ship by default).
2. `apply_profile(scanner_settings, profile)` resolves the chosen profile's overrides
   onto a `ScannerSettings` via `model_copy(update=...)` — the exact same mechanism
   the CLI's individual `--min-price`/`--min-gap-pct`/etc. flags already used before
   profiles existed.
3. The resolved `ScannerSettings` is handed to `build_scan_stages()` exactly as it
   would be without a profile involved. Every stage, `ScoringEngine`,
   `IndicatorEngine`, and `PatternEngine` downstream is unmodified and unaware.

This is why the same `PatternEngine`, running the same detectors, can evaluate
different research hypotheses "simply by switching profiles" (to use the original
framing this feature was proposed with): switching a profile is switching one typed
input value upstream of the pipeline, not adding a branch inside it. It's also why
this is safe to build well ahead of Market Replay/Backtester (Sprints 8/10, still
unbuilt): a future replay driver feeding historical data through this same pipeline
would compare profiles exactly the same way a live scan does today — nothing about
profile resolution depends on data being live vs. replayed.

**What a profile is not**: a trading strategy, a recommendation, or a signal that
"aggressive" outperforms "conservative." Profiles exist for historical validation,
replay, parameter tuning, and experimentation — see the module docstring in
`app/config/profiles.py` and CORE_SPEC.md's Configuration Philosophy section for the
full rationale.

## Where the Strategy Evaluation Engine Fits (Sprint 6)

`StrategyEngine` (`app.strategy.engine`) answers a different question than
`DecisionEngine`: not "should we trade this symbol at all," but *"given that we might,
which of our five known trade-setup archetypes best fits what's actually happening
here?"* Concretely:

1. `build_strategy_registry()` registers the five shipped `TradingStrategy`
   implementations (`GapAndGoStrategy`/`BullFlagStrategy`/`VwapBounceStrategy`/
   `OrbStrategy`/`EmaPullbackStrategy`), each tied to exactly one `PatternMatch.pattern_name`
   via the shared `SinglePatternStrategy` base (`app/strategy/trading_strategy.py`).
2. `StrategyRegistry.evaluate(context)` runs every registered strategy's `supports()`
   filter against `context.pattern_matches` first — a strategy whose pattern never
   fired is excluded entirely, not scored at zero — then calls `evaluate()` only on
   the ones that matched.
3. `StrategyEngine.evaluate(context)` sorts the matching `StrategyEvaluation`s by
   `suitability` → `confidence` → risk-adjusted quality (`trade_plan.expected_r`) →
   `strategy_name`, all descending except the last. Every key in that sort is a plain
   field on `StrategyEvaluation`, so "why did X rank above Y" is answerable by reading
   three numbers, never a hidden composite score.

**Never duplicated, only reused**: no `TradingStrategy` re-implements pattern
detection (`supports()`/`required_patterns()` only check `PatternMatch.pattern_name`s
`PatternEngine` already produced) or entry/stop/target math (`trade_plan()` calls the
existing `TradePlanner`, the same instance the standalone Decision Pipeline branch
uses). `required_profile()` is informational only — see "Where Research Profiles
Fit" above — a strategy's suitability is never gated on which profile screened the
candidate in.

**Explainability, extended, not reinvented**: `app.strategy.attribution.
build_strategy_attribution()` reuses Sprint 5's exact `Feature`/`FeatureContribution`/
`FeatureAttribution` models, extended with three new `Feature` members (`CONFIDENCE`,
`RESEARCH_PROFILE`, `TRADE_PLANNER`) rather than a parallel structure — see
CORE_SPEC.md's `app.research` entry.

**What a `StrategyEvaluation` is not**: a live trading recommendation or an order.
Same three non-negotiable properties as everything else in this document (no broker
integration, deterministic/replay-compatible, explainable) — `trade_plan` is an idea,
never something placed.
