from app.core.schemas.market_data import StockQuote
from app.core.schemas.watchlist import ScoreReason, WatchlistIndicators


class WatchlistScorer:
    """Scores a watchlist entry's live state and explains why, in the same
    transparent-heuristic spirit as `ScoringEngine`/`PatternEngine`/`ConfidenceEngine`
    -- tunable weights, not a backtested model. Default weights sum to 100.

    Every point awarded comes with a `ScoreReason` -- nothing is a black box.
    """

    def __init__(
        self,
        *,
        above_ema9_points: float = 35.0,
        above_ema20_points: float = 35.0,
        bullish_alignment_points: float = 30.0,
    ) -> None:
        self._above_ema9_points = above_ema9_points
        self._above_ema20_points = above_ema20_points
        self._bullish_alignment_points = bullish_alignment_points

    def score(
        self, quote: StockQuote, indicators: WatchlistIndicators
    ) -> tuple[float, list[ScoreReason]]:
        """Score `quote`/`indicators`, returning the total and every `ScoreReason` awarded."""
        reasons: list[ScoreReason] = []

        if indicators.ema9 is not None and quote.price > indicators.ema9:
            reasons.append(ScoreReason(label="Above EMA9", points=self._above_ema9_points))

        if indicators.ema20 is not None and quote.price > indicators.ema20:
            reasons.append(ScoreReason(label="Above EMA20", points=self._above_ema20_points))

        if (
            indicators.ema9 is not None
            and indicators.ema20 is not None
            and indicators.ema9 > indicators.ema20
        ):
            reasons.append(
                ScoreReason(
                    label="EMA9 above EMA20 (bullish alignment)",
                    points=self._bullish_alignment_points,
                )
            )

        score = sum(reason.points for reason in reasons)
        return score, reasons
