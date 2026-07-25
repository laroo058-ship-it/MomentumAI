from app.core.schemas.news import NewsItem
from app.providers.interfaces.news import NewsProvider


class NullNewsProvider(NewsProvider):
    """Placeholder used until a real news source is chosen."""

    def get_recent_headlines(self, symbol: str, *, limit: int = 10) -> list[NewsItem]:
        raise NotImplementedError("No news provider is configured yet.")
