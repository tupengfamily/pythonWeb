"""Plugin API — list, get, toggle enabled."""

from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select

from app.core.db import DbSession
from app.core.deps import CurrentUser
from app.models.plugin import Plugin
from app.models.source import Source
from app.services.scheduler import scheduler_service

router = APIRouter()


class PluginResponse(BaseModel):
    id: str
    name: str
    icon: str
    description: str | None
    layout: str
    columns: list[dict[str, Any]]
    refresh: dict[str, Any]
    enabled: bool
    sort_order: int
    version: str
    source_count: int


class PluginPatch(BaseModel):
    enabled: bool | None = None
    sort_order: int | None = None


@router.get("", response_model=list[PluginResponse])
async def list_plugins(
    user: CurrentUser, db: DbSession, include_disabled: bool = False
) -> list[PluginResponse]:
    stmt = select(Plugin)
    if not include_disabled:
        stmt = stmt.where(Plugin.enabled == True)  # noqa: E712
    stmt = stmt.order_by(Plugin.sort_order, Plugin.id)
    rows = (await db.execute(stmt)).scalars().all()

    # Count enabled sources per plugin
    src_count_rows = (
        await db.execute(
            select(Source.plugin_id, func.count(Source.id))
            .where(Source.enabled == True)  # noqa: E712
            .group_by(Source.plugin_id)
        )
    ).all()
    counts = {pid: c for pid, c in src_count_rows}

    return [
        PluginResponse(
            id=p.id,
            name=p.name,
            icon=p.icon,
            description=p.description,
            layout=p.layout,
            columns=p.columns or [],
            refresh=p.refresh or {},
            enabled=p.enabled,
            sort_order=p.sort_order,
            version=p.version,
            source_count=counts.get(p.id, 0),
        )
        for p in rows
    ]


@router.get("/{plugin_id}", response_model=PluginResponse)
async def get_plugin(plugin_id: str, user: CurrentUser, db: DbSession) -> PluginResponse:
    p = (await db.execute(select(Plugin).where(Plugin.id == plugin_id))).scalar_one_or_none()
    if p is None:
        raise HTTPException(status_code=404, detail="Plugin not found")
    src_count = (
        await db.execute(
            select(func.count(Source.id)).where(
                Source.plugin_id == plugin_id, Source.enabled == True  # noqa: E712
            )
        )
    ).scalar_one()
    return PluginResponse(
        id=p.id,
        name=p.name,
        icon=p.icon,
        description=p.description,
        layout=p.layout,
        columns=p.columns or [],
        refresh=p.refresh or {},
        enabled=p.enabled,
        sort_order=p.sort_order,
        version=p.version,
        source_count=src_count,
    )


@router.patch("/{plugin_id}", response_model=PluginResponse)
async def patch_plugin(
    plugin_id: str, body: PluginPatch, user: CurrentUser, db: DbSession
) -> PluginResponse:
    p = (await db.execute(select(Plugin).where(Plugin.id == plugin_id))).scalar_one_or_none()
    if p is None:
        raise HTTPException(status_code=404, detail="Plugin not found")

    enabled_changed = body.enabled is not None and body.enabled != p.enabled

    if body.enabled is not None:
        p.enabled = body.enabled
    if body.sort_order is not None:
        p.sort_order = body.sort_order

    await db.commit()
    await db.refresh(p)

    # Side effect: toggle scheduler jobs for all Sources of this plugin
    if enabled_changed:
        src_rows = (
            await db.execute(select(Source).where(Source.plugin_id == plugin_id))
        ).scalars().all()
        for s in src_rows:
            if p.enabled and s.enabled and s.refresh_interval_seconds > 0:
                scheduler_service.add_source_job(s.id, s.refresh_interval_seconds)
            else:
                scheduler_service.remove_source_job(s.id)

    return await get_plugin(plugin_id, user, db)