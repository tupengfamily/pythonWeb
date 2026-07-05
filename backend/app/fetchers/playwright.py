"""Playwright fetcher — Chromium headless fallback for anti-scraping sources.

Only invoked by `SchedulerService._run_fetch` when a Source has
`consecutive_failures >= 2` AND `fallback_enabled = true`. Per the
hot-news-spotlight design (D4), the playwright library is *lazily*
imported here so the normal (non-fallback) fetch path never pulls in
chromium or its dependencies.

Selector pipeline (item_selector / fields / summary_selector) is shared
with HTMLFetcher by reusing its `HTMLParser` import; this keeps a single
source of truth for DOM → ArticleItem mapping.
"""

from __future__ import annotations

import logging
from typing import Any

from app.fetchers.base import Fetcher
from app.services.article_store import ArticleItem

logger = logging.getLogger(__name__)


class PlaywrightFetcher(Fetcher):
    """type_name='playwright'. Renders Source URL via headless Chromium then
    delegates DOM parsing to HTMLFetcher's selector path.

    Lifecycle is module-level (single browser instance) to amortize the
    ~3s chromium cold start across many fallback calls. Call `await
    PlaywrightFetcher.close()` from the application shutdown path to
    release the browser.
    """

    type_name = "playwright"

    _playwright_ctx = None  # type: ignore[var-annotated]
    _browser = None  # type: ignore[var-annotated]
    _lock_init = False  # re-entry guard for the first launch

    async def fetch(self, config: dict[str, Any]) -> list[ArticleItem]:
        url = config.get("url")
        if not url:
            raise ValueError("Playwright fetcher requires 'url' in config")

        # Lazy import: only paid for when a fallback actually fires.
        from selectolax.parser import HTMLParser

        from app.fetchers.html import (
            SUMMARY_MAX_CHARS,
            _extract_summary,
            _truncate_summary,
        )

        timeout_ms = int(config.get("timeout", 20)) * 1000
        max_items = int(config.get("max_items", 50))
        item_selector = config.get("item_selector")
        if not item_selector:
            raise ValueError("Playwright fetcher requires 'item_selector' in config")
        fields: dict[str, str] = config.get("fields", {})
        if not fields:
            raise ValueError("Playwright fetcher requires 'fields' mapping in config")
        source_label = config.get("source_label", "网页")
        url_template = config.get("url_template")

        html = await self._render(url, timeout_ms)

        tree = HTMLParser(html)
        nodes = tree.css(item_selector)
        items: list[ArticleItem] = []

        # Textarea-as-JSON mode (mirror HTMLFetcher):
        # If the first matched node is a <textarea> holding JSON, the
        # rest is identical to HTMLFetcher's JSON branch. We keep the
        # logic inline rather than refactoring HTMLFetcher to avoid
        # touching the hot HTML path for a fallback-only codepath.
        if nodes and nodes[0].tag == "textarea":
            import json as _json

            records: list[dict[str, Any]] = []
            for node in nodes:
                txt = node.text()
                if not txt:
                    continue
                try:
                    parsed = _json.loads(txt)
                except _json.JSONDecodeError:
                    continue
                if isinstance(parsed, list):
                    records.extend(x for x in parsed if isinstance(x, dict))
                elif isinstance(parsed, dict):
                    records.append(parsed)

            for i, rec in enumerate(records[:max_items]):
                row: dict[str, Any] = {}
                for out_key, path in fields.items():
                    if not isinstance(path, str) or not path.startswith("__json."):
                        row[out_key] = None
                        continue
                    from app.fetchers.html import _resolve_json_path
                    row[out_key] = _resolve_json_path(rec, path[len("__json."):])
                title = row.get("title")
                if not title:
                    continue
                url_raw = row.get("url")
                if isinstance(url_raw, int) and url_template:
                    url_out = url_template.format(id=url_raw)
                elif isinstance(url_raw, str) and url_raw:
                    url_out = url_raw
                else:
                    continue
                items.append(
                    ArticleItem(
                        title=str(title),
                        url=url_out,
                        cover=row.get("cover"),
                        summary=_truncate_summary(row.get("summary")),
                        heat=0,
                        rank=i + 1,
                        author=row.get("author"),
                        extra={"source_label": source_label},
                    )
                )
            logger.info("Playwright fetched %d items from JSON list", len(items))
            return items

        # Normal DOM mode.
        for i, node in enumerate(nodes[:max_items]):
            record: dict[str, Any] = {}
            for key, selector in fields.items():
                if not isinstance(selector, str) or selector.startswith("__json."):
                    record[key] = None
                    continue
                if "::attr(" in selector:
                    sel, attr = selector.split("::attr(", 1)
                    attr = attr.rstrip(")")
                    found = node.css_first(sel.strip())
                    record[key] = found.attributes.get(attr) if found else None
                elif "::text" in selector:
                    sel = selector.replace("::text", "").strip()
                    found = node.css_first(sel)
                    record[key] = found.text(strip=True) if found else None
                else:
                    found = node.css_first(selector)
                    record[key] = found.text(strip=True) if found else None

            title_raw = record.get("title")
            title = title_raw.strip() if isinstance(title_raw, str) else title_raw
            link_raw = record.get("url") or record.get("link")
            link = link_raw.strip() if isinstance(link_raw, str) else link_raw
            if not title or not link:
                continue

            heat_raw = record.get("heat") or 0
            try:
                heat = int(heat_raw) if not isinstance(heat_raw, str) else int(
                    heat_raw.replace(",", "").replace("万", "0000").strip() or 0
                )
            except (ValueError, TypeError):
                heat = 0

            items.append(
                ArticleItem(
                    title=str(title),
                    url=str(link),
                    cover=record.get("cover") or record.get("image"),
                    summary=_truncate_summary(
                        record.get("summary")
                        or _extract_summary(node, config.get("summary_selector"))
                    ),
                    heat=heat,
                    rank=i + 1,
                    author=record.get("author"),
                    extra={"source_label": source_label},
                )
            )

        logger.info("Playwright fetched %d items from %s", len(items), url)
        return items

    async def _render(self, url: str, timeout_ms: int) -> str:
        """Render `url` in headless Chromium and return the post-JS HTML."""
        # Lazy import — never paid for unless fallback fires.
        from playwright.async_api import async_playwright

        playwright = await self._ensure_browser()
        browser = self._browser
        # `_ensure_browser` stores the launched browser on the class.
        # `playwright` here is the Playwright context (async_playwright()
        # manager) — `new_context()` lives on the *browser*, not on the
        # manager. Earlier revs hit this with AttributeError.
        context = await browser.new_context()
        try:
            page = await context.new_page()
            await page.goto(url, timeout=timeout_ms, wait_until="domcontentloaded")
            # Best-effort: let lazy-loaded DOM settle a beat. We keep
            # this bounded because failures should bubble up, not hang.
            try:
                await page.wait_for_load_state("networkidle", timeout=min(5000, timeout_ms))
            except Exception:
                pass
            html = await page.content()
            return html
        finally:
            await context.close()

    async def _ensure_browser(self):
        """Lazy-start a single chromium process. Module-level singleton."""
        if self._browser is not None:
            return self._playwright_ctx

        from playwright.async_api import async_playwright

        if self._lock_init:
            # Another coroutine is already starting it; spin briefly.
            import asyncio
            for _ in range(50):
                await asyncio.sleep(0.1)
                if self._browser is not None:
                    return self._playwright_ctx

        self._lock_init = True
        try:
            self._playwright_ctx = await async_playwright().start()
            self._browser = await self._playwright_ctx.chromium.launch(headless=True)
            logger.info("Playwright chromium launched (lazy)")
            return self._playwright_ctx
        finally:
            self._lock_init = False

    @classmethod
    async def close(cls) -> None:
        """Release chromium. Safe to call multiple times; safe to call
        when chromium was never started (no-op)."""
        if cls._browser is not None:
            try:
                await cls._browser.close()
            except Exception as e:  # pragma: no cover - shutdown best-effort
                logger.warning("Error closing playwright browser: %s", e)
            cls._browser = None
        if cls._playwright_ctx is not None:
            try:
                await cls._playwright_ctx.stop()
            except Exception as e:  # pragma: no cover
                logger.warning("Error stopping playwright context: %s", e)
            cls._playwright_ctx = None


# Module-level singleton for the FetcherRegistry. We instantiate once
# and the registry reuses the same object — its class-level state
# (`_browser`, `_playwright_ctx`) survives across calls.
instance = PlaywrightFetcher()