"""Settings API: get/update system configuration."""

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.core.db import DbSession
from app.core.deps import CurrentUser
from app.models.setting import Setting
from app.services.scheduler import scheduler_service

router = APIRouter()

# Known settings keys (with their defaults)
DEFAULT_SETTINGS: dict[str, Any] = {
    "timezone": "Asia/Shanghai",
    "scheduler_enabled": True,
    "article_retention_days": 30,
    "theme": "light",
    "primary_color": None,
}


async def _get_or_default(db, key: str) -> Any:
    result = await db.execute(select(Setting).where(Setting.key == key))
    setting = result.scalar_one_or_none()
    return setting.value if setting else DEFAULT_SETTINGS.get(key)


@router.get("")
async def list_settings(user: CurrentUser, db: DbSession) -> dict[str, Any]:
    """Return all settings with defaults applied."""
    out: dict[str, Any] = {}
    for key in DEFAULT_SETTINGS:
        out[key] = await _get_or_default(db, key)
    return out


class SettingsUpdate(BaseModel):
    timezone: str | None = None
    scheduler_enabled: bool | None = None
    article_retention_days: int | None = Field(default=None, ge=1, le=3650)
    theme: str | None = None
    primary_color: str | None = None

    @field_validator("theme")
    @classmethod
    def validate_theme(cls, v: str | None) -> str | None:
        if v is None:
            return v
        allowed = {"light", "dark", "light-min", "dark-min", "blue-pro"}
        if v not in allowed:
            raise ValueError(f"theme must be one of {sorted(allowed)}")
        return v

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, v: str | None) -> str | None:
        if v is None:
            return v
        try:
            ZoneInfo(v)
        except ZoneInfoNotFoundError as e:
            raise ValueError(f"Unknown timezone: {v}") from e
        return v

    @field_validator("primary_color")
    @classmethod
    def validate_primary_color(cls, v: str | None) -> str | None:
        if v is None or v == "":
            return None
        s = v.strip()
        if not (s.startswith("#") and len(s) in (4, 7)):
            raise ValueError("primary_color must be #RGB or #RRGGBB hex")
        return s


@router.patch("")
async def update_settings(
    body: SettingsUpdate, user: CurrentUser, db: DbSession
) -> dict[str, Any]:
    """Update one or more settings; persist + apply side-effects."""
    updates = body.model_dump(exclude_unset=True)
    if not updates:
        return await list_settings(user, db)

    for key, value in updates.items():
        result = await db.execute(select(Setting).where(Setting.key == key))
        setting = result.scalar_one_or_none()
        if setting is None:
            setting = Setting(key=key, value=value)
            db.add(setting)
        else:
            setting.value = value

    await db.commit()

    # Side-effects
    if "scheduler_enabled" in updates:
        if updates["scheduler_enabled"]:
            await scheduler_service.start()
        else:
            await scheduler_service.stop()

    return await list_settings(user, db)