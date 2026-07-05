"""GameMeta model — registered SPA games."""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class GameMeta(Base):
    __tablename__ = "game_meta"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    icon: Mapped[str] = mapped_column(String(16), default="🎮", nullable=False)
    category: Mapped[str] = mapped_column(
        String(32), default="other", nullable=False
    )  # puzzle|board|arcade|other
    path: Mapped[str] = mapped_column(String(255), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    version: Mapped[str] = mapped_column(String(32), default="1.0.0", nullable=False)
    installed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class GameSave(Base):
    """Per-user mid-game state. One row per (user_id, game_slug).

    The `state_json` blob is opaque to the backend — the engine on the
    frontend owns its shape. `mode` and `difficulty` are kept as
    first-class columns so the sidebar can surface "you have a PvAI
    medium game in progress" without parsing the blob.
    """

    __tablename__ = "game_saves"
    __table_args__ = (
        UniqueConstraint("user_id", "game_slug", name="uq_game_saves_user_slug"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    game_slug: Mapped[str] = mapped_column(String(64), nullable=False)
    mode: Mapped[str | None] = mapped_column(String(16), nullable=True)
    difficulty: Mapped[str | None] = mapped_column(String(16), nullable=True)
    state_json: Mapped[Any] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )