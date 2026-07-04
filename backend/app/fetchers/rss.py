"""RSS fetcher — uses feedparser + httpx."""

import logging
from datetime import datetime, timezone
from typing import Any

import feedparser
import httpx

from app.fetchers.base import Fetcher
from app.services.article_store import ArticleItem

logger = logging.getLogger(__name__)


class RSSFetcher(Fetcher):
    type_name = "rss"

    async def fetch(self, config: dict[str, Any]) -> list[ArticleItem]:
        url = config.get("url")
        if not url:
            raise ValueError("RSS fetcher requires 'url' in config")

        headers = config.get("headers", {})
        timeout = config.get("timeout", 20)
        max_items = config.get("max_items", 50)

        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            resp = await client.get(url, headers=headers)
            resp.raise_for_status()
            content = resp.text

        feed = feedparser.parse(content)
        items: list[ArticleItem] = []
        for i, entry in enumerate(feed.entries[:max_items]):
            title = getattr(entry, "title", "").strip()
            link = getattr(entry, "link", "").strip()
            if not title or not link:
                continue
            summary = getattr(entry, "summary", None) or getattr(entry, "description", None)
            author = getattr(entry, "author", None)
            published = None
            if hasattr(entry, "published_parsed") and entry.published_parsed:
                try:
                    published = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)
                except Exception:
                    pass
            elif hasattr(entry, "updated_parsed") and entry.updated_parsed:
                try:
                    published = datetime(*entry.updated_parsed[:6], tzinfo=timezone.utc)
                except Exception:
                    pass

            items.append(
                ArticleItem(
                    title=title,
                    url=link,
                    summary=summary[:500] if summary else None,
                    author=author,
                    published_at=published,
                    rank=i + 1,
                )
            )

        logger.info("RSS fetched %d items from %s", len(items), url)
        return items