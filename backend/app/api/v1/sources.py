"""Source API: CRUD + manual refresh."""

from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.core.db import DbSession
from app.core.deps import CurrentUser
from app.models.source import Source
from app.services import source_service

router = APIRouter()


class SourceResponse(BaseModel):
    id: int
    plugin_id: str
    key: str
    name: str
    type: str
    config: dict[str, Any]
    enabled: bool
    refresh_interval_seconds: int
    last_fetched_at: datetime | None
    last_status: str
    last_error: str | None
    # hot-news-spotlight: expose the fallback gate + the failure counter
    # so the Sources page can show status without a separate API call.
    consecutive_failures: int = 0
    fallback_enabled: bool = True


class SourceCreate(BaseModel):
    plugin_id: str
    key: str
    name: str
    type: str = Field(pattern="^(rss|html|api|custom)$")
    config: dict[str, Any] = Field(default_factory=dict)
    enabled: bool = False
    refresh_interval_seconds: int = Field(default=0, ge=0, le=86400)
    # hot-news-spotlight: operator can opt out of the playwright downgrade
    # path even when consecutive_failures crosses 2.
    fallback_enabled: bool = True


class SourceUpdate(BaseModel):
    name: str | None = None
    type: str | None = None
    config: dict[str, Any] | None = None
    enabled: bool | None = None
    refresh_interval_seconds: int | None = None
    fallback_enabled: bool | None = None


def _to_resp(s: Source) -> SourceResponse:
    return SourceResponse(
        id=s.id,
        plugin_id=s.plugin_id,
        key=s.key,
        name=s.name,
        type=s.type,
        config=s.config or {},
        enabled=s.enabled,
        refresh_interval_seconds=s.refresh_interval_seconds,
        last_fetched_at=s.last_fetched_at,
        last_status=s.last_status,
        last_error=s.last_error,
        consecutive_failures=s.consecutive_failures or 0,
        fallback_enabled=bool(s.fallback_enabled),
    )


@router.get("", response_model=list[SourceResponse])
async def list_sources(
    user: CurrentUser,
    db: DbSession,
    plugin_id: str | None = Query(None),
):
    sources = await source_service.list_sources(db, plugin_id)
    return [_to_resp(s) for s in sources]


@router.post("", response_model=SourceResponse, status_code=201)
async def create_source(body: SourceCreate, user: CurrentUser, db: DbSession):
    s = await source_service.create_source(db, body.model_dump())
    return _to_resp(s)


@router.get("/{source_id}", response_model=SourceResponse)
async def get_source(source_id: int, user: CurrentUser, db: DbSession):
    s = await source_service.get_source(db, source_id)
    if s is None:
        raise HTTPException(404, "Source not found")
    return _to_resp(s)


@router.patch("/{source_id}", response_model=SourceResponse)
async def update_source(
    source_id: int, body: SourceUpdate, user: CurrentUser, db: DbSession
):
    updates = body.model_dump(exclude_unset=True)
    s = await source_service.update_source(db, source_id, updates)
    return _to_resp(s)


@router.delete("/{source_id}", status_code=204)
async def delete_source(source_id: int, user: CurrentUser, db: DbSession):
    await source_service.delete_source(db, source_id)
    return None


@router.post("/{source_id}/refresh", status_code=202)
async def refresh_source(source_id: int, user: CurrentUser, db: DbSession):
    task_id = await source_service.trigger_refresh(db, source_id)
    return {"task_id": task_id}