from datetime import UTC, datetime
from pathlib import Path

import typer

from app.confidence import ConfidenceEngine
from app.config.profiles import apply_profile, build_profile_registry
from app.config.settings import get_settings
from app.core.logger import logger
from app.core.pipeline import Pipeline
from app.core.schemas.market_data import MarketSnapshot, StockQuote
from app.core.schemas.regime import RegimeInput
from app.core.schemas.strategy import StrategyMatch
from app.core.trading_day import TradingDayEngine
from app.database.session import Database
from app.decision import DecisionEngine
from app.indicators.engine import IndicatorEngine
from app.journal import TradeJournal, compute_statistics
from app.providers.implementations.yahoo import YahooMarketDataProvider
from app.regime.engine import MarketRegimeEngine
from app.risk import PositionSizer
from app.risk.models import PositionSizeRequest, SizingMethod
from app.scanner.pipeline import build_scan_stages
from app.scanner.scoring import to_scan_results
from app.strategy import MomentumWindowStrategy
from app.watchlist import (
    AlertEngine,
    BullishAlignmentRule,
    ScoreThresholdRule,
    build_watchlist_manager,
)

app = typer.Typer(help="MomentumAI command-line interface.")


@app.command()
def show_config() -> None:
    """Print the currently active application settings."""
    settings = get_settings()
    for field_name, value in settings.model_dump().items():
        typer.echo(f"{field_name}={value}")


@app.command()
def init_db() -> None:
    """Create all database tables for the configured database URL."""
    settings = get_settings()
    db = Database(settings.database_url)
    db.connect()
    db.create_all()
    logger.info("Initialized database at {}", settings.database_url)
    typer.echo(f"Database initialized at {settings.database_url}")


@app.command()
def classify(
    symbol: str = typer.Argument(..., help="Ticker symbol, used for labeling output only."),
    prices: str = typer.Option(..., "--prices", help="Comma-separated prices, oldest first."),
) -> None:
    """Classify the market regime for a comma-separated price series."""
    price_values = [float(p.strip()) for p in prices.split(",")]
    regime_input = RegimeInput(symbol=symbol, prices=price_values)
    regime_settings = get_settings().regime
    engine = MarketRegimeEngine(
        trend_threshold=regime_settings.trend_threshold,
        volatility_threshold=regime_settings.volatility_threshold,
    )
    result = engine.classify(regime_input)

    logger.info("Classified {} as {}", symbol, result.regime.value)
    typer.echo(f"{symbol}: {result.regime.value} (confidence={result.confidence:.2f})")
    for name, value in result.metrics.items():
        typer.echo(f"  {name}={value:.4f}")


@app.command()
def size_position(
    account_size: float = typer.Option(..., "--account-size", help="Account equity in dollars."),
    entry: float = typer.Option(..., "--entry", help="Planned entry price."),
    stop: float = typer.Option(..., "--stop", help="Planned stop price."),
    risk_pct: float = typer.Option(
        1.0, "--risk-pct", help="Percent of account to risk, e.g. 1.0 for 1%."
    ),
) -> None:
    """Suggest a share count from account size, entry, stop, and risk % (Percent Risk).

    Caps (`max_shares`/`max_position_value`) come from `RiskSettings` (see
    `show-config`'s `risk` fields); nothing here is hardcoded.
    """
    sizer = PositionSizer(settings=get_settings().risk)
    request = PositionSizeRequest(
        method=SizingMethod.PERCENT_RISK,
        entry_price=entry,
        stop_price=stop,
        account_size=account_size,
        risk_pct=risk_pct,
    )
    result = sizer.size(request)

    logger.info("Sized position: {} shares", result.shares)
    typer.echo(f"Shares:          {result.shares}")
    typer.echo(f"Risk per share:  {result.risk_per_share:.2f}")
    typer.echo(f"Total risk:      {result.total_risk:.2f}")
    typer.echo(f"Position value:  {result.position_value:.2f}")
    if result.warnings:
        typer.echo("Warnings:")
        for warning in result.warnings:
            typer.echo(f"  {warning}")


@app.command()
def research_profiles() -> None:
    """List available Research Profiles (see app/config/research_profiles.yaml).

    These are research hypotheses for `scan --profile <name>` -- historical
    validation, replay, parameter tuning, experimentation -- not trading-style
    recommendations.
    """
    registry = build_profile_registry()
    for research_profile in registry.all():
        typer.echo(f"{research_profile.name}: {research_profile.description}")


@app.command()
def scan(
    symbols: str = typer.Option(..., "--symbols", help="Comma-separated ticker symbols."),
    min_price: float | None = typer.Option(None, help="Override configured minimum price."),
    max_price: float | None = typer.Option(None, help="Override configured maximum price."),
    min_gap_pct: float | None = typer.Option(
        None, help="Override configured minimum overnight gap percent."
    ),
    min_rvol: float | None = typer.Option(None, help="Override configured minimum RVOL."),
    profile: str = typer.Option(
        "default",
        "--profile",
        help="Research Profile to apply (see app/config/research_profiles.yaml); "
        "individual --min-price/etc. options still override on top of it.",
    ),
    with_confidence: bool = typer.Option(
        False, "--with-confidence", help="Also print a Trade Confidence breakdown per survivor."
    ),
    with_decision: bool = typer.Option(
        False,
        "--with-decision",
        help="Also print a Decision Record (entry/stop/targets) per survivor.",
    ),
    journal_path: str = typer.Option(
        "data/journal.jsonl",
        "--journal-path",
        help="Where every Decision Record is automatically journaled (with --with-decision).",
    ),
) -> None:
    """Run the momentum scanner over a symbol list and print a report card per survivor.

    Thresholds default to the configured `ScannerSettings` (see `show-config`),
    optionally re-based on a named `--profile` (a Research Profile -- a research
    hypothesis, not a trading-style recommendation; see
    `app/config/research_profiles.yaml`); any of the options below overrides just
    that one value on top of either.
    """
    tickers = [symbol.strip().upper() for symbol in symbols.split(",")]

    profile_registry = build_profile_registry()
    research_profile = profile_registry.get(profile)
    if research_profile is None:
        available = ", ".join(p.name for p in profile_registry.all())
        typer.echo(f"Unknown profile '{profile}'. Available: {available}")
        raise typer.Exit(code=1)

    overrides = {
        "price_min": min_price,
        "price_max": max_price,
        "gap_min_pct": min_gap_pct,
        "rvol_min": min_rvol,
    }
    scanner_settings = apply_profile(get_settings().scanner, research_profile).model_copy(
        update={key: value for key, value in overrides.items() if value is not None}
    )
    stages = build_scan_stages(settings=scanner_settings)
    candidates = Pipeline(stages).run(tickers)
    results = to_scan_results(candidates)

    logger.info("Scanned {} symbol(s), {} survived", len(tickers), len(results))
    if not results:
        typer.echo("No candidates survived the scan.")
        return

    typer.echo(
        f"{'SYMBOL':<8}{'PRICE':>8}{'GAP%':>8}{'RVOL':>7}{'FLOAT':>9}"
        f"{'NEWS':>6}{'VWAP':>7}{'PATTERNS':>32}{'SCORE':>7}"
    )
    for result in results:
        float_str = f"{result.shares_float / 1_000_000:.1f}M" if result.shares_float else "-"
        vwap_str = "-" if result.above_vwap is None else ("Above" if result.above_vwap else "Below")
        patterns_str = ",".join(pattern.value for pattern in result.patterns) or "-"
        typer.echo(
            f"{result.symbol:<8}"
            f"{result.price or 0:>8.2f}"
            f"{result.gap_pct or 0:>7.1f}%"
            f"{result.rvol or 0:>6.1f}x"
            f"{float_str:>9}"
            f"{result.catalyst or '-':>6}"
            f"{vwap_str:>7}"
            f"{patterns_str:>32}"
            f"{result.score:>7.1f}"
        )

    if with_confidence or with_decision:
        session = TradingDayEngine().get_session()
        now = datetime.now(UTC)
        indicator_engine = IndicatorEngine(YahooMarketDataProvider())
        strategy = MomentumWindowStrategy()
        confidence_engine = ConfidenceEngine()
        decision_engine = DecisionEngine()

        market_snapshot = MarketSnapshot(
            timestamp=now,
            session=session,
            quotes=[
                StockQuote(
                    symbol=candidate.symbol,
                    price=candidate.price,
                    volume=candidate.bars[-1].volume if candidate.bars else 0,
                    timestamp=now,
                )
                for candidate in candidates
                if candidate.price is not None
            ],
        )

        if with_confidence:
            typer.echo()
            typer.echo(f"{'SYMBOL':<8}{'SCORE':>8}{'CONFIDENCE':>12}{'GRADE':>7}  REASONS")

        journal = TradeJournal()
        journal_file = Path(journal_path)
        if with_decision:
            if journal_file.exists():
                journal.load(journal_file)
            typer.echo()
            typer.echo(f"{'SYMBOL':<8}{'REGIME':>10}{'ENTRY':>10}{'STOP':>10}  TARGETS")

        for result in results:
            indicators = indicator_engine.snapshot(result.symbol)
            strategy_match = StrategyMatch(
                symbol=result.symbol,
                strategy_name=type(strategy).__name__,
                matched=strategy.can_trade(session),
                timestamp=now,
            )
            confidence = confidence_engine.score(
                market_snapshot, indicators, result, strategy_match, now=now
            )

            if with_confidence:
                reasons_str = ", ".join(reason.label for reason in confidence.reasons) or "-"
                typer.echo(
                    f"{confidence.symbol:<8}"
                    f"{confidence.score:>8.1f}"
                    f"{confidence.confidence:>12.1f}"
                    f"{confidence.grade.value:>7}  {reasons_str}"
                )
                if confidence.warnings:
                    typer.echo(f"  warnings: {', '.join(confidence.warnings)}")

            if with_decision:
                decision = decision_engine.decide(
                    result, indicators, strategy_match, confidence, now=now
                )
                journal.record(decision, confidence, indicators)

                entry_str = f"{decision.entry:.2f}" if decision.entry is not None else "-"
                stop_str = f"{decision.stop:.2f}" if decision.stop is not None else "-"
                targets_str = ", ".join(f"{t.label}={t.price:.2f}" for t in decision.targets) or "-"
                typer.echo(
                    f"{decision.symbol:<8}"
                    f"{decision.market_regime.value:>10}"
                    f"{entry_str:>10}"
                    f"{stop_str:>10}  {targets_str}"
                )
                if decision.warnings:
                    typer.echo(f"  warnings: {', '.join(decision.warnings)}")

        if with_decision:
            journal.save(journal_file)
            typer.echo()
            typer.echo(f"Journaled {len(results)} decision(s) to {journal_path}")


@app.command()
def watchlist(
    symbols: str = typer.Option(..., "--symbols", help="Comma-separated ticker symbols."),
    score_threshold: float = typer.Option(
        70.0, help="Alert when a watched symbol's score is at or above this."
    ),
    with_indicators: bool = typer.Option(
        False, "--with-indicators", help="Also print a full indicator snapshot per symbol."
    ),
) -> None:
    """Track symbols live: quote, indicators, an explainable score, and alerts.

    For candidates that already survived a scan -- this doesn't re-run Price/Gap/RVOL
    filtering, just tracks the given symbols through the day. Ranked by score,
    highest first; scoring weights come from `ScannerSettings` (see `show-config`).
    """
    tickers = [symbol.strip().upper() for symbol in symbols.split(",")]
    alert_engine = AlertEngine(
        rules=[ScoreThresholdRule(threshold=score_threshold), BullishAlignmentRule()]
    )
    manager = build_watchlist_manager(YahooMarketDataProvider(), alert_engine=alert_engine)
    for symbol in tickers:
        manager.add_symbol(symbol)

    entries = manager.refresh()
    logger.info("Refreshed watchlist for {} symbol(s)", len(entries))

    typer.echo(f"{'SYMBOL':<8}{'PRICE':>10}{'EMA9':>10}{'EMA20':>10}{'SCORE':>8}  REASONS")
    for entry in entries:
        ema9 = f"{entry.indicators.ema9:.2f}" if entry.indicators.ema9 is not None else "-"
        ema20 = f"{entry.indicators.ema20:.2f}" if entry.indicators.ema20 is not None else "-"
        reasons_str = ", ".join(f"{r.label} (+{r.points:.0f})" for r in entry.reasons) or "-"
        typer.echo(
            f"{entry.symbol:<8}"
            f"{entry.quote.price:>10.2f}"
            f"{ema9:>10}"
            f"{ema20:>10}"
            f"{entry.score:>8.1f}  {reasons_str}"
        )

    alerts = alert_engine.evaluate(entries)
    if alerts:
        typer.echo()
        typer.echo("Alerts:")
        for alert in alerts:
            typer.echo(f"  [{alert.rule_name}] {alert.message}")

    if with_indicators:
        indicator_engine = IndicatorEngine(YahooMarketDataProvider())
        typer.echo()
        typer.echo(
            f"{'SYMBOL':<8}{'VWAP':>10}{'RVOL':>8}{'OR HIGH':>10}{'OR LOW':>10}"
            f"{'SUPPORT':>10}{'RESIST':>10}"
        )
        for entry in entries:
            snapshot = indicator_engine.snapshot(entry.symbol)
            vwap = f"{snapshot.vwap:.2f}" if snapshot.vwap is not None else "-"
            rvol = f"{snapshot.rvol:.1f}x" if snapshot.rvol is not None else "-"
            or_high = f"{snapshot.opening_range.high:.2f}" if snapshot.opening_range else "-"
            or_low = f"{snapshot.opening_range.low:.2f}" if snapshot.opening_range else "-"
            support = (
                f"{snapshot.support_resistance.support:.2f}" if snapshot.support_resistance else "-"
            )
            resistance = (
                f"{snapshot.support_resistance.resistance:.2f}"
                if snapshot.support_resistance
                else "-"
            )
            typer.echo(
                f"{snapshot.symbol:<8}{vwap:>10}{rvol:>8}{or_high:>10}{or_low:>10}"
                f"{support:>10}{resistance:>10}"
            )


@app.command()
def journal_stats(
    journal_path: str = typer.Option(
        "data/journal.jsonl", "--journal-path", help="Journal file to summarize."
    ),
    ticker: str | None = typer.Option(
        None, "--ticker", help="Only include entries for this ticker."
    ),
) -> None:
    """Print aggregate statistics over a journaled Decision Record history.

    Populated automatically by `scan --with-decision` -- every Decision Record it
    produces is journaled to `--journal-path` (default `data/journal.jsonl`).
    """
    journal_file = Path(journal_path)
    if not journal_file.exists():
        typer.echo(f"No journal found at {journal_path}.")
        return

    journal = TradeJournal()
    journal.load(journal_file)
    entries = journal.search(ticker=ticker) if ticker else journal.all_entries()
    stats = compute_statistics(entries)

    typer.echo(f"Total entries:   {stats.total_entries}")
    typer.echo(f"Planned:         {stats.planned_count}")
    typer.echo(f"No trade:        {stats.no_trade_count}")
    typer.echo(f"Avg confidence:  {stats.average_confidence:.1f}")
    typer.echo(f"Avg score:       {stats.average_score:.1f}")
    if stats.regime_counts:
        typer.echo(f"By regime:       {stats.regime_counts}")
    if stats.strategy_counts:
        typer.echo(f"By strategy:     {stats.strategy_counts}")


def main() -> None:
    """Entry point for the `momentumai` console script."""
    app()


if __name__ == "__main__":
    main()
