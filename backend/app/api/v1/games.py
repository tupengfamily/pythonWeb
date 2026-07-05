"""Games API: list + toggle enabled + per-user save state."""

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel
from sqlalchemy import select

from app.core.db import DbSession
from app.core.deps import CurrentUser
from app.models.game import GameMeta, GameSave
from app.schemas.game_save import GameSaveRead, GameSaveSummary, GameSaveUpsert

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


# === Per-user save state ============================================
#
# Sub-router on /saves. Split off so the literal `/saves` path can never
# collide with `PATCH /{game_id}` even if a future game is named "saves".

saves_router = APIRouter(prefix="/saves", tags=["game-saves"])


def _to_summary(s: GameSave) -> GameSaveSummary:
    return GameSaveSummary(
        game_slug=s.game_slug,
        mode=s.mode,
        difficulty=s.difficulty,
        updated_at=s.updated_at,
    )


def _to_read(s: GameSave) -> GameSaveRead:
    return GameSaveRead(
        game_slug=s.game_slug,
        mode=s.mode,
        difficulty=s.difficulty,
        state=s.state_json,
        created_at=s.created_at,
        updated_at=s.updated_at,
    )


@saves_router.get("", response_model=list[GameSaveSummary])
async def list_saves(user: CurrentUser, db: DbSession):
    """Return all saves for the current user (no state blobs)."""
    rows = (
        await db.execute(
            select(GameSave)
            .where(GameSave.user_id == user.id)
            .order_by(GameSave.updated_at.desc())
        )
    ).scalars().all()
    return [_to_summary(s) for s in rows]


@saves_router.get("/{slug}", response_model=GameSaveRead)
async def get_save(slug: str, user: CurrentUser, db: DbSession):
    """Return the full save for one game. 404 if no save exists."""
    row = (
        await db.execute(
            select(GameSave).where(
                GameSave.user_id == user.id, GameSave.game_slug == slug
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(404, "No save for this game")
    return _to_read(row)


@saves_router.put("/{slug}", response_model=GameSaveRead)
async def upsert_save(
    slug: str, body: GameSaveUpsert, user: CurrentUser, db: DbSession
):
    """Create or overwrite the save for one (user, game).

    The opaque `state` blob is owned by the frontend engine — we don't
    validate its shape. `mode` and `difficulty` are echoed back if
    provided so the sidebar can surface "PvAI medium in progress".
    """
    existing = (
        await db.execute(
            select(GameSave).where(
                GameSave.user_id == user.id, GameSave.game_slug == slug
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        existing = GameSave(
            user_id=user.id,
            game_slug=slug,
            mode=body.mode,
            difficulty=body.difficulty,
            state_json=body.state,
        )
        db.add(existing)
    else:
        existing.mode = body.mode
        existing.difficulty = body.difficulty
        existing.state_json = body.state
    await db.commit()
    await db.refresh(existing)
    return _to_read(existing)


@saves_router.delete("/{slug}", status_code=204)
async def delete_save(slug: str, user: CurrentUser, db: DbSession):
    """Idempotent: deleting a non-existent save returns 204, not 404."""
    existing = (
        await db.execute(
            select(GameSave).where(
                GameSave.user_id == user.id, GameSave.game_slug == slug
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        await db.delete(existing)
        await db.commit()
    return Response(status_code=204)


router.include_router(saves_router)