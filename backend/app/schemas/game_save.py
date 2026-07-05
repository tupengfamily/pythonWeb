"""Game save API schemas.

Two read shapes:
- `GameSaveSummary`: lightweight, used for the list-saves endpoint and
  sidebar "you have a save" indicator. No `state` blob.
- `GameSaveRead`: full read with the opaque `state` blob.

One write shape:
- `GameSaveUpsert`: client PUT body. `state` is mandatory; `mode` and
  `difficulty` are optional but we encourage sending them so the
  sidebar can display context.
"""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class GameSaveSummary(BaseModel):
    """Lightweight metadata returned by GET /games/saves."""

    game_slug: str
    mode: str | None
    difficulty: str | None
    updated_at: datetime


class GameSaveUpsert(BaseModel):
    """PUT body for upserting a save."""

    state: dict[str, Any] = Field(..., description="Opaque game-state blob")
    mode: str | None = Field(None, max_length=16)
    difficulty: str | None = Field(None, max_length=16)


class GameSaveRead(GameSaveUpsert):
    """Full save with server-managed metadata."""

    game_slug: str
    created_at: datetime
    updated_at: datetime