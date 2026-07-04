"""Site model — manually bookmarked site (nav-wall)."""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Site(Base):
    __tablename__ = "sites"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    icon: Mapped[str | None] = mapped_column(String(512), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False, default="默认")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # === 2026-07-04: like + embed support ===
    is_favorited: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="0"
    )
    # 'new_tab' (open in a new browser tab) or 'iframe' (render in-app
    # via /embed/:id which proxies the remote page in a sandboxed iframe).
    embed_mode: Mapped[str] = mapped_column(
        String(8), nullable=False, default="new_tab", server_default="new_tab"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    __table_args__ = (
        # Unique on URL among non-deleted rows
        # Note: MySQL doesn't natively support partial unique indexes by `deleted_at IS NULL`,
        # so we keep a non-partial unique index on url and rely on the soft-delete
        # pattern at the application layer.
        Index("ix_sites_url", "url", unique=True),
        # Fast lookup of the "loved" subset shown under the sidebar item.
        Index("ix_sites_is_favorited", "is_favorited"),
    )
