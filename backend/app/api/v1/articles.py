"""Article API: query by plugin/source with pagination."""

from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, select

from app.core.db import DbSession
from app.core.deps import CurrentUser
from app.models.article import Article
from app.models.source import Source

router = APIRouter()


class ArticleResponse(BaseModel):
    id: int
    source_id: int
    plugin_id: str
    title: str
    url: str
    cover: str | None
    summary: str | None
    heat: int
    rank: int
    author: str | None
    published_at: datetime | None
    fetched_at: datetime
    extra: dict[str, Any]


class ArticleList(BaseModel):
    items: list[ArticleResponse]
    total: int
    page: int
    page_size: int
    has_more: bool


def _to_resp(a: Article, source_name: str | None = None) -> ArticleResponse:
    extra = dict(a.extra or {})
    if source_name:
        extra.setdefault("source_label", source_name)
    return ArticleResponse(
        id=a.id,
        source_id=a.source_id,
        plugin_id=a.plugin_id,
        title=a.title,
        url=a.url,
        cover=a.cover,
        summary=a.summary,
        heat=a.heat,
        rank=a.rank,
        author=a.author,
        published_at=a.published_at,
        fetched_at=a.fetched_at,
        extra=extra,
    )


@router.get("", response_model=ArticleList)
async def list_articles(
    user: CurrentUser,
    db: DbSession,
    plugin_id: str | None = Query(None),
    source_id: int | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    stmt = select(Article)
    if plugin_id:
        stmt = stmt.where(Article.plugin_id == plugin_id)
    if source_id:
        stmt = stmt.where(Article.source_id == source_id)

    # total
    total = (
        await db.execute(select(func.count()).select_from(stmt.subquery()))
    ).scalar_one()

    # order by rank asc, fetched_at desc
    stmt = stmt.order_by(Article.rank.asc(), Article.fetched_at.desc())
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)
    rows = (await db.execute(stmt)).scalars().all()

    # fetch source names in one query for "source_label" extra
    src_ids = {a.source_id for a in rows}
    src_map: dict[int, str] = {}
    if src_ids:
        src_rows = (
            await db.execute(select(Source.id, Source.name).where(Source.id.in_(src_ids)))
        ).all()
        src_map = {sid: sname for sid, sname in src_rows}

    items = [_to_resp(a, src_map.get(a.source_id)) for a in rows]
    return ArticleList(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        has_more=page * page_size < total,
    )


@router.get("/{article_id}", response_model=ArticleResponse)
async def get_article(
    article_id: int,
    user: CurrentUser,
    db: DbSession,
):
    """Single article detail. Used by the article detail page (F1)."""
    res = await db.execute(select(Article).where(Article.id == article_id))
    a = res.scalar_one_or_none()
    if a is None:
        raise HTTPException(404, f"article {article_id} not found")
    src_name = (
        await db.execute(select(Source.name).where(Source.id == a.source_id))
    ).scalar_one_or_none()
    return _to_resp(a, src_name)