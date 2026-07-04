"""Todo model — manual note with rich-text / markdown / plain / code body.

Stores the body in two columns for the two user-facing formats:
  - body:       Markdown / plain / code source text (the "edit" view)
  - body_html:  pre-rendered HTML for fast read views
The frontend may also persist TipTap JSON in `body_json`, which is the
authoritative form for `rich` items.
"""

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


# Content type values; kept short so they fit in the SQL ENUM-style column
# and the UI button labels.
TYPE_PLAIN = "plain"
TYPE_RICH = "rich"
TYPE_MARKDOWN = "markdown"
TYPE_CODE = "code"
CONTENT_TYPES = (TYPE_PLAIN, TYPE_RICH, TYPE_MARKDOWN, TYPE_CODE)

STATUS_PENDING = "pending"
STATUS_DONE = "done"
STATUSES = (STATUS_PENDING, STATUS_DONE)

PRIORITY_LOW = "low"
PRIORITY_NORMAL = "normal"
PRIORITY_HIGH = "high"
PRIORITIES = (PRIORITY_LOW, PRIORITY_NORMAL, PRIORITY_HIGH)


class Todo(Base):
    __tablename__ = "todos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    # "plain" | "rich" | "markdown" | "code"
    content_type: Mapped[str] = mapped_column(
        String(16), nullable=False, default=TYPE_PLAIN
    )
    body: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Server-rendered HTML for read views (filled by API on write for
    # `markdown` and `rich`; for `plain`/`code` it equals a simple escape).
    body_html: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Optional TipTap JSON for `rich` items — kept verbatim so the editor
    # can rehydrate without losing fidelity.
    body_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default=STATUS_PENDING
    )
    priority: Mapped[str] = mapped_column(
        String(16), nullable=False, default=PRIORITY_NORMAL
    )
    category: Mapped[str] = mapped_column(String(64), nullable=False, default="默认")
    tags: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    # For `code` items — the language hint (e.g. "python", "sql").
    code_language: Mapped[str | None] = mapped_column(String(32), nullable=True)

    # Optional due date — ISO 8601 string for portability across DBs.
    due_at: Mapped[str | None] = mapped_column(String(32), nullable=True)

    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    __table_args__ = (
        Index("ix_todos_status_priority", "status", "priority"),
        Index("ix_todos_category", "category"),
    )
