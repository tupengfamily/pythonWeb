"""Source model — a configured content fetcher."""

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Source(Base):
    __tablename__ = "sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    plugin_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    key: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    type: Mapped[str] = mapped_column(String(16), nullable=False)  # rss|html|api|custom
    config: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    enabled: Mapped[bool] = mapped_column(default=False, nullable=False)
    refresh_interval_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    last_fetched_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_status: Mapped[str] = mapped_column(
        String(16), default="never", nullable=False
    )  # success|failed|never
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Failure tracking & fallback gate (added 2026-07-05 by hot-news-spotlight).
    # consecutive_failures counts back-to-back failed fetches and resets to 0
    # on any success. fallback_enabled lets the operator opt out of the
    # playwright downgrade path even when consecutive_failures >= 2.
    consecutive_failures: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )
    fallback_enabled: Mapped[bool] = mapped_column(default=True, nullable=False)

    scheduler_job_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    __table_args__ = (
        Index("ix_sources_plugin_key", "plugin_id", "key", unique=True),
    )