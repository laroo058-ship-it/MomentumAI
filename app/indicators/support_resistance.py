from app.core.schemas.indicators import SupportResistance
from app.core.schemas.market_data import PriceBar


def compute_support_resistance(
    bars: list[PriceBar], *, lookback: int = 20
) -> SupportResistance | None:
    """The lowest low (support) and highest high (resistance) over the trailing `lookback` bars.

    A simple, transparent v1 heuristic -- like `MarketRegimeEngine`/`ScoringEngine`/
    `PatternEngine`, not a tuned/backtested model. `None` if there's no history at all.
    """
    if not bars:
        return None
    window = bars[-lookback:]
    return SupportResistance(
        support=min(bar.low for bar in window),
        resistance=max(bar.high for bar in window),
    )
