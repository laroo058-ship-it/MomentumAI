from app.core.schemas.watchlist import WatchlistEntry


def rank_candidates(entries: list[WatchlistEntry]) -> list[WatchlistEntry]:
    """Return `entries` sorted by score, highest first."""
    return sorted(entries, key=lambda entry: entry.score, reverse=True)
