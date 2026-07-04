"""API fetcher — JSON HTTP with configurable field mapping."""

import logging
from typing import Any

import httpx

from app.fetchers.base import Fetcher
from app.services.article_store import ArticleItem

logger = logging.getLogger(__name__)


class APIFetcher(Fetcher):
    type_name = "api"

    async def fetch(self, config: dict[str, Any]) -> list[ArticleItem]:
        url = config.get("url")
        if not url:
            raise ValueError("API fetcher requires 'url' in config")

        method = (config.get("method") or "GET").upper()
        headers = {
            "User-Agent": "Mozilla/5.0 (compatible; PersonalHub/0.1)",
        }
        headers.update(config.get("headers", {}))
        params = config.get("params", {})
        body = config.get("body")
        timeout = config.get("timeout", 20)

        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            if method == "GET":
                resp = await client.get(url, headers=headers, params=params)
            elif method == "POST":
                resp = await client.post(
                    url, headers=headers, params=params, json=body
                )
            else:
                raise ValueError(f"Unsupported HTTP method: {method}")
            resp.raise_for_status()
            data = resp.json()

        mapping: dict[str, str] = config.get("mapping", {}).get("fields", {})
        if not mapping:
            # Fallback: treat top-level list as items
            if isinstance(data, list):
                items_root = data
            else:
                items_root = data.get("data", data.get("items", [data]))
            items = []
            for i, raw in enumerate(items_root):
                if not isinstance(raw, dict):
                    continue
                title = raw.get("title") or raw.get("name")
                link = raw.get("url") or raw.get("link") or raw.get("href")
                if not title or not link:
                    continue
                items.append(
                    ArticleItem(
                        title=str(title),
                        url=str(link),
                        cover=raw.get("cover") or raw.get("image"),
                        summary=raw.get("summary") or raw.get("description"),
                        heat=int(raw.get("heat") or raw.get("score") or 0),
                        rank=int(raw.get("rank") or i + 1),
                        author=raw.get("author"),
                    )
                )
            logger.info("API fetched %d items (no mapping) from %s", len(items), url)
            return items

        # With mapping: support dotted paths like "target.title"
        items_root = config.get("mapping", {}).get("items")
        if items_root:
            # Items path with dot-separated keys (very simple)
            data = _resolve_path(data, items_root)
        if not isinstance(data, list):
            data = [data]

        items: list[ArticleItem] = []
        for i, raw in enumerate(data):
            if not isinstance(raw, dict):
                continue
            record: dict[str, Any] = {}
            for out_key, path in mapping.items():
                record[out_key] = _resolve_path(raw, path)

            title = (record.get("title") or "").strip() if isinstance(record.get("title"), str) else record.get("title")
            link = (record.get("url") or record.get("link") or "").strip() if isinstance(record.get("url"), str) else record.get("url")
            if not title or not link:
                continue

            heat_raw = record.get("heat") or 0
            try:
                # Some sources return "1234万" or with commas
                if isinstance(heat_raw, str):
                    heat = int(heat_raw.replace(",", "").replace("万", "0000").replace("热度", "").strip() or 0)
                else:
                    heat = int(heat_raw)
            except (ValueError, TypeError):
                heat = 0

            items.append(
                ArticleItem(
                    title=str(title),
                    url=str(link),
                    cover=record.get("cover"),
                    summary=record.get("summary"),
                    heat=heat,
                    rank=int(record.get("rank") or i + 1),
                    author=record.get("author"),
                )
            )

        logger.info("API fetched %d items from %s", len(items), url)
        return items


def _resolve_path(data: Any, path: str) -> Any:
    """Resolve dotted path like 'target.title' against dict/list."""
    cur = data
    for segment in path.split("."):
        if cur is None:
            return None
        if isinstance(cur, dict):
            cur = cur.get(segment)
        elif isinstance(cur, list):
            try:
                cur = cur[int(segment)]
            except (ValueError, IndexError):
                return None
        else:
            return None
    return cur