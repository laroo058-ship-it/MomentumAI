from datetime import datetime

from pydantic import BaseModel, ConfigDict


class TradePlan(BaseModel):
    """`TradePlanner.plan()`'s explainable output -- a synthesis of a `DecisionRecord`'s
    price levels with pattern/confidence context into one final plan, never an order.

    `suggested_entry`/`suggested_stop`/`target_1`/`target_2`/`expected_r` are all
    `None` together whenever the source `DecisionRecord` itself has no entry (a
    withheld/`NO_TRADE` decision) -- `rationale` always says why, echoing the
    `DecisionRecord`'s own reasons/warnings rather than re-deriving them. `expected_r`
    is the reward-to-risk multiple of `target_2` (the task's "expected_R", renamed to
    the snake_case this codebase uses everywhere else -- see e.g. `ema9`/`atr`/`vwap`).
    """

    model_config = ConfigDict(frozen=True)

    symbol: str
    suggested_entry: float | None
    suggested_stop: float | None
    target_1: float | None
    target_2: float | None
    expected_r: float | None
    confidence: float
    rationale: str
    timestamp: datetime
