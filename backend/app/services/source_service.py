"""Source CRUD service — orchestrates DB and scheduler."""

import logging
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models.source import Source
from app.services.scheduler import scheduler_service

logger = logging.getLogger(__name__)


async def list_sources(db, plugin_id: str | None = None) -> list[Source]:
    stmt = select(Source)
    if plugin_id:
        stmt = stmt.where(Source.plugin_id == plugin_id)
    stmt = stmt.order_by(Source.plugin_id, Source.id)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_source(db, source_id: int) -> Source | None:
    return (
        await db.execute(select(Source).where(Source.id == source_id))
    ).scalar_one_or_none()


async def create_source(db, payload: dict[str, Any]) -> Source:
    # Validate
    if payload.get("type") not in ("rss", "html", "api", "custom"):
        raise HTTPException(400, "type must be one of rss/html/api/custom")
    if payload.get("type") == "rss" and not payload.get("config", {}).get("url"):
        raise HTTPException(422, "rss source requires config.url")
    if payload.get("type") == "html":
        cfg = payload.get("config", {})
        if not cfg.get("url") or not cfg.get("item_selector"):
            raise HTTPException(422, "html source requires config.url and config.item_selector")

    source = Source(**payload)
    db.add(source)
    try:
        await db.commit()
    except IntegrityError as e:
        await db.rollback()
        raise HTTPException(409, f"Source with this (plugin_id, key) already exists: {e}")
    await db.refresh(source)

    if source.enabled and source.refresh_interval_seconds > 0:
        scheduler_service.add_source_job(source.id, source.refresh_interval_seconds)
    return source


async def update_source(db, source_id: int, payload: dict[str, Any]) -> Source:
    source = await get_source(db, source_id)
    if source is None:
        raise HTTPException(404, "Source not found")
    for k, v in payload.items():
        setattr(source, k, v)
    await db.commit()
    await db.refresh(source)

    # Reschedule
    scheduler_service.remove_source_job(source.id)
    if source.enabled and source.refresh_interval_seconds > 0:
        scheduler_service.add_source_job(source.id, source.refresh_interval_seconds)
    return source


async def delete_source(db, source_id: int) -> None:
    source = await get_source(db, source_id)
    if source is None:
        raise HTTPException(404, "Source not found")
    scheduler_service.remove_source_job(source.id)
    await db.delete(source)
    await db.commit()


async def trigger_refresh(db, source_id: int) -> int:
    """Create a FetchTask and dispatch to scheduler immediately."""
    from app.models.fetch_task import FetchTask
    from datetime import datetime, timezone

    source = await get_source(db, source_id)
    if source is None:
        raise HTTPException(404, "Source not found")
    task = FetchTask(source_id=source_id, status="pending")
    db.add(task)
    await db.commit()
    await db.refresh(task)

    # Schedule immediate execution
    import asyncio
    asyncio.create_task(scheduler_service._run_fetch(source_id))
    return task.id