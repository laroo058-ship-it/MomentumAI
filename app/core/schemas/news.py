from datetime import datetime

from pydantic import BaseModel, ConfigDict


class NewsItem(BaseModel):
    """A single news headline related to a symbol."""

    model_config = ConfigDict(frozen=True)

    title: str
    url: str
    source: str
    published_at: datetime
