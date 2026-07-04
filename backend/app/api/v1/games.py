"""Games API: list + toggle enabled."""

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select

from app.core.db import DbSession
from app.core.deps import CurrentUser
from app.models.game import GameMeta

router = APIRouter()


class GameResponse(BaseModel):
    id: str
    name: str
    description: str | None
    icon: str
    category: str
    path: str
    enabled: bool
    sort_order: int
    version: str
    installed_at: datetime


class GamePatch(BaseModel):
    enabled: bool | None = None
    sort_order: int | None = None


def _to_resp(g: GameMeta) -> GameResponse:
    return GameResponse(
        id=g.id,
        name=g.name,
        description=g.description,
        icon=g.icon,
        category=g.category,
        path=g.path,
        enabled=g.enabled,
        sort_order=g.sort_order,
        version=g.version,
        installed_at=g.installed_at,
    )


@router.get("", response_model=list[GameResponse])
async def list_games(
    user: CurrentUser,
    db: DbSession,
    category: str | None = Query(None),
    include_disabled: bool = Query(False),
):
    stmt = select(GameMeta)
    if category:
        stmt = stmt.where(GameMeta.category == category)
    if not include_disabled:
        stmt = stmt.where(GameMeta.enabled == True)  # noqa: E712
    stmt = stmt.order_by(GameMeta.sort_order, GameMeta.id)
    rows = (await db.execute(stmt)).scalars().all()
    return [_to_resp(g) for g in rows]


@router.patch("/{game_id}", response_model=GameResponse)
async def patch_game(
    game_id: str, body: GamePatch, user: CurrentUser, db: DbSession
):
    g = (
        await db.execute(select(GameMeta).where(GameMeta.id == game_id))
    ).scalar_one_or_none()
    if g is None:
        raise HTTPException(404, "Game not found")
    if body.enabled is not None:
        g.enabled = body.enabled
    if body.sort_order is not None:
        g.sort_order = body.sort_order
    await db.commit()
    await db.refresh(g)
    return _to_resp(g)