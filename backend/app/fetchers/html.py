"""HTML fetcher — CSS selector-based extraction via selectolax.

Item selectors may be normal DOM tags OR `<textarea>` elements holding
JSON arrays (e.g. 网易云 music pre-caches 200 songs as JSON in a
server-injected <textarea>). For textareas, each entry in the parsed
array is treated as an item, and field selectors use the syntax
`__json.<dot.path>` to extract values from the JSON object.
"""

import json
import logging
import re
from typing import Any

import httpx
from selectolax.parser import HTMLParser

from app.fetchers.base import Fetcher
from app.services.article_store import ArticleItem

logger = logging.getLogger(__name__)


def _resolve_json_path(obj: Any, path: str) -> Any:
    """Resolve a dotted path like `artists[0].name` against a JSON object.

    Supports `name`, `artists[0].name`, `tags[2]`, etc. Returns None if
    any segment is missing or indices are out of range.
    """
    tokens = re.findall(r"[^.\[\]]+|\[\d+\]", path)
    cur = obj
    for tok in tokens:
        if tok.startswith("[") and tok.endswith("]"):
            idx = int(tok[1:-1])
            if not isinstance(cur, list) or idx >= len(cur):
                return None
            cur = cur[idx]
        else:
            if not isinstance(cur, dict) or tok not in cur:
                return None
            cur = cur[tok]
    return cur


# Summary truncation policy (hot-news-spotlight spec):
#   - 120 UTF-8 *characters*, not bytes
#   - trailing ellipsis "…" when truncated
#   - None / empty stay None
SUMMARY_MAX_CHARS = 120


def _truncate_summary(value: Any) -> str | None:
    """Normalize and truncate summary text to SUMMARY_MAX_CHARS characters.

    Returns None for falsy or non-string input; returns the trimmed text
    otherwise. If the trimmed length exceeds SUMMARY_MAX_CHARS, appends
    a trailing "…" (still respecting the char budget).
    """
    if not value or not isinstance(value, str):
        return None
    text = value.strip()
    if not text:
        return None
    if len(text) <= SUMMARY_MAX_CHARS:
        return text
    # Keep budget for the ellipsis itself.
    return text[: SUMMARY_MAX_CHARS - 1].rstrip() + "…"


def _extract_summary(node: Any, selector: str | None) -> str | None:
    """Apply `summary_selector` against a list-item node and return its text.

    Mirrors the field-selector DSL used elsewhere:
      - `selector::text`        → take the stripped text content
      - `selector::attr(name)`  → take the value of attribute `name`
      - `selector`              → take text() of the first match

    No selector means no summary. An unmatched or empty selector returns
    None — callers should treat that as "summary unavailable", not as an
    error (per spec: selector 命中空文本 → summary 为 null).
    """
    if not selector:
        return None
    text_val: str | None = None
    if "::attr(" in selector:
        sel, attr = selector.split("::attr(", 1)
        attr = attr.rstrip(")")
        found = node.css_first(sel.strip())
        text_val = found.attributes.get(attr) if found else None
    elif "::text" in selector:
        sel = selector.replace("::text", "").strip()
        found = node.css_first(sel)
        text_val = found.text(strip=True) if found else None
    else:
        found = node.css_first(selector)
        text_val = found.text(strip=True) if found else None
    if not text_val or not isinstance(text_val, str):
        return None
    return text_val or None


class HTMLFetcher(Fetcher):
    type_name = "html"

    async def fetch(self, config: dict[str, Any]) -> list[ArticleItem]:
        url = config.get("url")
        if not url:
            raise ValueError("HTML fetcher requires 'url' in config")
        item_selector = config.get("item_selector")
        if not item_selector:
            raise ValueError("HTML fetcher requires 'item_selector' in config")
        fields: dict[str, str] = config.get("fields", {})
        if not fields:
            raise ValueError("HTML fetcher requires 'fields' mapping in config")

        headers = {
            "User-Agent": "Mozilla/5.0 (compatible; PersonalHub/0.1; +https://github.com/personal-hub)"
        }
        headers.update(config.get("headers", {}))
        timeout = config.get("timeout", 20)
        max_items = config.get("max_items", 50)
        url_template = config.get("url_template")
        source_label = config.get("source_label", "网页")

        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            resp = await client.get(url, headers=headers)
            resp.raise_for_status()
            html = resp.text

            tree = HTMLParser(html)
            nodes = tree.css(item_selector)
            items: list[ArticleItem] = []

            # === Pagination support ===
            # If `pagination.max_pages > 1` is configured, fetch subsequent
            # pages by appending `?start=25&start=50&...` and merging the
            # matches. This lets us scrape paginated lists (e.g. 豆瓣 top250
            # is 25 per page × 10 pages) without rewriting the fetcher.
            # We keep the pagination requests inside the same async with
            # block so we share the client's connection pool — and don't
            # trip the "client closed" runtime error when paging fires.
            pagination = config.get("pagination") or {}
            if pagination.get("max_pages", 1) > 1 and nodes:
                base_url = url
                param = pagination.get("param", "start")
                step = int(pagination.get("step", 25))
                max_pages = int(pagination.get("max_pages", 1))
                extra_nodes = []
                for page_idx in range(1, max_pages):
                    sep = "&" if ("?" in base_url) else "?"
                    page_url = f"{base_url}{sep}{param}={page_idx * step}"
                    try:
                        page_resp = await client.get(page_url, headers=headers)
                        page_resp.raise_for_status()
                        page_tree = HTMLParser(page_resp.text)
                        extra_nodes.extend(page_tree.css(item_selector))
                    except httpx.HTTPError as e:
                        logger.warning("Pagination page %d failed: %s", page_idx, e)
                        break
                # Prepend extras so rank order matches page order
                nodes = extra_nodes + nodes

        # === Textarea-as-JSON mode ===
        # 网易云 injects 200 songs as JSON in a <textarea> with id
        # "song-list-pre-data". The whole content is a JSON array.
        if nodes and nodes[0].tag == "textarea":
            records: list[dict[str, Any]] = []
            for node in nodes:
                txt = node.text()
                if not txt:
                    continue
                try:
                    parsed = json.loads(txt)
                except json.JSONDecodeError:
                    continue
                if isinstance(parsed, list):
                    records.extend(x for x in parsed if isinstance(x, dict))
                elif isinstance(parsed, dict):
                    records.append(parsed)
            return self._build_json_items(records, fields, url_template, source_label, max_items)

        # === Normal DOM mode ===
        for i, node in enumerate(nodes[:max_items]):
            record: dict[str, Any] = {}
            for key, selector in fields.items():
                if selector.startswith("__json."):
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

            title = (record.get("title") or "").strip() if isinstance(record.get("title"), str) else record.get("title")
            link = (record.get("url") or record.get("link") or "").strip() if isinstance(record.get("url"), str) else record.get("url")
            if not title or not link:
                continue

            heat_raw = record.get("heat") or 0
            try:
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
                    cover=record.get("cover") or record.get("image"),
                    summary=_truncate_summary(_extract_summary(node, config.get("summary_selector"))),
                    heat=heat,
                    rank=i + 1,
                    author=record.get("author"),
                    extra={"source_label": source_label},
                )
            )

        logger.info("HTML fetched %d items from %s", len(items), url)
        return items

    def _build_json_items(
        self,
        records: list[dict[str, Any]],
        fields: dict[str, str],
        url_template: str | None,
        source_label: str,
        max_items: int,
    ) -> list[ArticleItem]:
        items: list[ArticleItem] = []
        for i, rec in enumerate(records[:max_items]):
            row: dict[str, Any] = {}
            for out_key, path in fields.items():
                if not path.startswith("__json."):
                    row[out_key] = None
                    continue
                row[out_key] = _resolve_json_path(rec, path[len("__json."):])
            title = (row.get("title") or "").strip() if isinstance(row.get("title"), str) else row.get("title")
            if not title:
                continue
            url_raw = row.get("url")
            url: str = ""
            if isinstance(url_raw, int) and url_template:
                url = url_template.format(id=url_raw)
            elif isinstance(url_raw, str) and url_raw:
                url = url_raw
            if not url:
                continue

            items.append(
                ArticleItem(
                    title=str(title),
                    url=url,
                    cover=row.get("cover"),
                    summary=_truncate_summary(row.get("summary")),
                    heat=0,
                    rank=i + 1,
                    author=row.get("author"),
                    extra={"source_label": source_label},
                )
            )
        logger.info("HTML fetched %d items from JSON list", len(items))
        return items
