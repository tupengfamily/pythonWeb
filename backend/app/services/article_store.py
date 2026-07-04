"""Article storage — upsert by (source_id, hash)."""

import hashlib
import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.mysql import insert as mysql_insert

from app.models.article import Article

logger = logging.getLogger(__name__)


@dataclass
class ArticleItem:
    """Normalized item returned by a Fetcher."""
    title: str
    url: str
    cover: str | None = None
    summary: str | None = None
    heat: int = 0
    rank: int = 0
    author: str | None = None
    published_at: datetime | None = None
    extra: dict[str, Any] | None = None


def compute_hash(url: str, title: str) -> str:
    """Stable hash for de-dup. Includes title to handle URL collisions."""
    raw = f"{url}::{title}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


async def store_articles(
    session, plugin_id: str, source_id: int, items: list[ArticleItem]
) -> tuple[int, int]:
    """Bulk upsert articles. Returns (inserted_count, updated_count).

    Uses MySQL's `INSERT ... ON DUPLICATE KEY UPDATE` to upsert atomically:
    this avoids the "select-then-insert" race that puts the session in
    PendingRollbackError when concurrent inserts collide on the
    unique index. The ROW_COUNT() return value lets us know whether
    the row was newly inserted (1) or just updated (2, MySQL convention
    where 2 means "updated").
    """
    if not items:
        return 0, 0

    inserted = 0
    updated = 0
    for item in items:
        h = compute_hash(item.url, item.title)
        # On duplicate key, refresh mutable fields. The CAST to JSON
        # accepts the dict as a JSON literal on the MySQL side.
        stmt = mysql_insert(Article).values(
            source_id=source_id,
            plugin_id=plugin_id,
            title=item.title,
            url=item.url,
            cover=item.cover,
            summary=item.summary,
            heat=item.heat,
            rank=item.rank,
            author=item.author,
            published_at=item.published_at,
            hash=h,
            extra=item.extra or {},
        )
        upsert_stmt = stmt.on_duplicate_key_update(
            title=stmt.inserted.title,
            url=stmt.inserted.url,
            cover=stmt.inserted.cover,
            summary=stmt.inserted.summary,
            heat=stmt.inserted.heat,
            rank=stmt.inserted.rank,
            author=stmt.inserted.author,
            published_at=stmt.inserted.published_at,
            # fetched_at has `server_default=now()` on the model — MySQL
            # bumps it implicitly on UPDATE. Including it in the VALUES
            # would require a value here, but we don't have one in
            # ArticleItem. Trust the column default instead.
            extra=stmt.inserted.extra,
        )
        try:
            result = await session.execute(upsert_stmt)
            # MySQL: rowcount=1 for INSERT, 2 for UPDATE (per affected-rows
            # convention when ON DUPLICATE KEY UPDATE fires).
            rc = result.rowcount or 0
            if rc == 1:
                inserted += 1
            elif rc >= 2:
                updated += 1
            else:
                # 0 = "no change" (already in identical state) — count as update
                updated += 1
        except Exception as e:
            logger.warning(
                "Failed to upsert article (source=%s, title=%r): %s",
                source_id, item.title[:30], e,
            )
            # Roll back the single failing statement so the session can
            # continue with the rest of the batch.
            await session.rollback()

    await session.commit()
    return inserted, updated