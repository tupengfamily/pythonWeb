"""Fetcher interface — base for all content adapters."""

from abc import ABC, abstractmethod
from typing import Any

from app.services.article_store import ArticleItem


class Fetcher(ABC):
    """Base class. Subclass and register via FetcherRegistry."""

    type_name: str = ""

    @abstractmethod
    async def fetch(self, config: dict[str, Any]) -> list[ArticleItem]:
        """Fetch and parse; return normalized ArticleItems."""
        raise NotImplementedError