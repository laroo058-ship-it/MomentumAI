"""Tracks scanner candidates through the trading day.

`manager.py` (`WatchlistManager`/`build_watchlist_manager`), `quote_cache.py`
(`QuoteCache`), `scoring.py` (`WatchlistScorer`), `alerts.py`
(`AlertRule`/`AlertEngine`), `candidate.py` (`rank_candidates`), and
`history.py` (`WatchlistHistory`) are real, working, tested implementations.
`favorites.py` remains a placeholder -- favoriting wasn't part of this sprint.
"""

from app.watchlist.alerts import (
    AlertEngine,
    AlertRule,
    BullishAlignmentRule,
    ScoreThresholdRule,
    TradableWindowRule,
)
from app.watchlist.candidate import rank_candidates
from app.watchlist.history import WatchlistHistory
from app.watchlist.manager import WatchlistManager, build_watchlist_manager
from app.watchlist.quote_cache import QuoteCache
from app.watchlist.scoring import WatchlistScorer

__all__ = [
    "AlertEngine",
    "AlertRule",
    "BullishAlignmentRule",
    "ScoreThresholdRule",
    "TradableWindowRule",
    "QuoteCache",
    "WatchlistHistory",
    "WatchlistManager",
    "build_watchlist_manager",
    "WatchlistScorer",
    "rank_candidates",
]
