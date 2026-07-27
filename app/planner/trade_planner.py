from datetime import UTC, datetime

from app.core.pipeline import Stage
from app.core.schemas.scanner import ScanCandidate
from app.core.schemas.trade import Trade, TradeSide


class TradePlannerStage(Stage[ScanCandidate, Trade]):
    """Turns ranked, pattern-tagged candidates into trade plans (entry/stop/target/size).

    Produces `Trade` ideas only -- no broker/order integration of any kind. Candidates
    missing a price (didn't survive `PriceFilter`) or below `min_score` don't produce a
    trade at all.
    """

    name = "trade_planner"

    def __init__(
        self,
        *,
        stop_pct: float = 0.03,
        reward_multiple: float = 2.0,
        account_equity: float = 100_000.0,
        risk_pct_per_trade: float = 0.01,
        min_score: float = 0.0,
    ) -> None:
        self._stop_pct = stop_pct
        self._reward_multiple = reward_multiple
        self._account_equity = account_equity
        self._risk_pct_per_trade = risk_pct_per_trade
        self._min_score = min_score

    def apply(self, candidates: list[ScanCandidate]) -> list[Trade]:
        """Plan a `Trade` for each priced, sufficiently-scored candidate; drop the rest."""
        trades = []
        for candidate in candidates:
            trade = self._plan(candidate)
            if trade is not None:
                trades.append(trade)
        return trades

    def _plan(self, candidate: ScanCandidate) -> Trade | None:
        if candidate.price is None:
            return None
        if (candidate.score or 0.0) < self._min_score:
            return None

        entry = candidate.price
        stop = entry * (1 - self._stop_pct)
        risk_per_share = entry - stop
        if risk_per_share <= 0:
            return None

        target = entry + self._reward_multiple * risk_per_share
        risk_amount = self._account_equity * self._risk_pct_per_trade
        quantity = int(risk_amount / risk_per_share)
        if quantity <= 0:
            return None

        return Trade(
            symbol=candidate.symbol,
            side=TradeSide.BUY,
            quantity=quantity,
            price=entry,
            stop_price=stop,
            target_price=target,
            timestamp=datetime.now(UTC),
            reason=self._build_reason(candidate),
        )

    @staticmethod
    def _build_reason(candidate: ScanCandidate) -> str:
        parts = [*candidate.matched_criteria, *(pattern.value for pattern in candidate.patterns)]
        return ", ".join(parts) if parts else "momentum scan"
