import typer

from app.config.settings import get_settings
from app.core.logger import logger
from app.core.pipeline import Pipeline
from app.core.schemas.regime import RegimeInput
from app.database.session import Database
from app.regime.engine import MarketRegimeEngine
from app.scanner.pipeline import build_scan_stages
from app.scanner.scoring import to_scan_results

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
    result = MarketRegimeEngine().classify(regime_input)

    logger.info("Classified {} as {}", symbol, result.regime.value)
    typer.echo(f"{symbol}: {result.regime.value} (confidence={result.confidence:.2f})")
    for name, value in result.metrics.items():
        typer.echo(f"  {name}={value:.4f}")


@app.command()
def scan(
    symbols: str = typer.Option(..., "--symbols", help="Comma-separated ticker symbols."),
    min_price: float | None = typer.Option(None, help="Override configured minimum price."),
    max_price: float | None = typer.Option(None, help="Override configured maximum price."),
    min_gap_pct: float | None = typer.Option(
        None, help="Override configured minimum overnight gap percent."
    ),
    min_rvol: float | None = typer.Option(None, help="Override configured minimum RVOL."),
) -> None:
    """Run the momentum scanner over a symbol list and print a report card per survivor.

    Thresholds default to the configured `ScannerSettings` (see `show-config`); any of
    the options below overrides just that one value for this run.
    """
    tickers = [symbol.strip().upper() for symbol in symbols.split(",")]
    overrides = {
        "price_min": min_price,
        "price_max": max_price,
        "gap_min_pct": min_gap_pct,
        "rvol_min": min_rvol,
    }
    scanner_settings = get_settings().scanner.model_copy(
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


def main() -> None:
    """Entry point for the `momentumai` console script."""
    app()


if __name__ == "__main__":
    main()
