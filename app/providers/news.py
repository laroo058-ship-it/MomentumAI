from abc import ABC, abstractmethod

from app.core.schemas.news import NewsItem


class NewsProvider(ABC):
    """Supplies recent news headlines for a symbol."""

    @abstractmethod
    def get_recent_headlines(self, symbol: str, *, limit: int = 10) -> list[NewsItem]:
        """Return recent headlines for `symbol`, most recent first."""


class NullNewsProvider(NewsProvider):
    """Placeholder used until a real news source is chosen."""

    def get_recent_headlines(self, symbol: str, *, limit: int = 10) -> list[NewsItem]:
        raise NotImplementedError("No news provider is configured yet.")
