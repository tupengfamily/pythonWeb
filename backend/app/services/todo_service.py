"""Todo service — CRUD + status toggles.

The body_html is computed server-side for `markdown` items (no client
round-trip needed) and copied from body for `plain`/`code`. For `rich`
items the client pre-renders via TipTap and sends body_json; we just
store it.
"""

import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.todo import (
    PRIORITY_HIGH,
    PRIORITY_LOW,
    PRIORITY_NORMAL,
    STATUS_DONE,
    STATUS_PENDING,
    Todo,
)
from app.schemas.todo import TodoCreate, TodoUpdate

logger = logging.getLogger(__name__)


def _render_html(content_type: str, body: str | None) -> str | None:
    if body is None:
        return None
    if content_type == "markdown":
        # `markdown` is optional; only render if installed. Fall back to
        # escaped text + preserving newlines so the read view still works.
        try:
            import markdown  # python-markdown
            return markdown.markdown(
                body,
                extensions=["fenced_code", "tables", "sane_lists", "nl2br"],
            )
        except ImportError:
            return f"<pre style='white-space:pre-wrap'>{_escape(body)}</pre>"
    if content_type == "plain":
        return f"<p style='white-space:pre-wrap'>{_escape(body)}</p>"
    if content_type == "code":
        return f"<pre><code class='language-{_escape(_hint_lang(body))}'>{_escape(body)}</code></pre>"
    # `rich` — the client sends HTML directly in `body`, body_json is the source.
    return body


def _hint_lang(body: str) -> str:
    # Best-effort language detection; the actual language is on the model.
    return ""


def _escape(s: str) -> str:
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _to_dict(t: Todo) -> dict[str, Any]:
    return {
        "id": t.id,
        "title": t.title,
        "content_type": t.content_type,
        "body": t.body,
        "body_html": t.body_html,
        "body_json": t.body_json,
        "status": t.status,
        "priority": t.priority,
        "category": t.category,
        "tags": list(t.tags or []),
        "code_language": t.code_language,
        "due_at": t.due_at,
        "sort_order": t.sort_order,
        "created_at": t.created_at,
        "updated_at": t.updated_at,
        "completed_at": t.completed_at,
    }


async def list_todos(
    db: AsyncSession,
    *,
    status: str | None = None,
    category: str | None = None,
    search: str | None = None,
    page: int = 1,
    page_size: int = 50,
) -> tuple[list[Todo], int]:
    stmt = select(Todo)
    if status:
        stmt = stmt.where(Todo.status == status)
    if category:
        stmt = stmt.where(Todo.category == category)
    if search:
        like = f"%{search}%"
        stmt = stmt.where(Todo.title.like(like) | Todo.body.like(like))

    total = (
        await db.execute(select(func.count()).select_from(stmt.subquery()))
    ).scalar_one()
    # Pending first (priority desc, due asc, created desc); done goes last.
    stmt = stmt.order_by(
        Todo.status.asc(),  # 'done' > 'pending' alphabetically, but we want pending first
        Todo.priority.desc(),
        Todo.sort_order.asc(),
        Todo.id.desc(),
    )
    # NOTE: MySQL utf8mb4 `status` collation is utf8mb4_0900_ai_ci by
    # default; `pending` > `done` alphabetically. We force pending first
    # in the API by an explicit CASE.
    from sqlalchemy import case
    stmt = stmt.order_by(
        case(
            (Todo.status == STATUS_PENDING, 0),
            (Todo.status == STATUS_DONE, 1),
            else_=2,
        ).asc(),
        Todo.priority.desc(),
        Todo.sort_order.asc(),
        Todo.id.desc(),
    )
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)
    rows = (await db.execute(stmt)).scalars().all()
    return list(rows), total


async def get_todo(db: AsyncSession, todo_id: int) -> Todo | None:
    res = await db.execute(select(Todo).where(Todo.id == todo_id))
    return res.scalar_one_or_none()


async def create_todo(db: AsyncSession, data: TodoCreate) -> Todo:
    payload = data.model_dump()
    body = payload.pop("body", None)
    ctype = payload.get("content_type", "plain")
    body_html = _render_html(ctype, body)
    t = Todo(
        body=body,
        body_html=body_html,
        **payload,
    )
    db.add(t)
    await db.commit()
    await db.refresh(t)
    return t


async def update_todo(
    db: AsyncSession, todo_id: int, data: TodoUpdate
) -> Todo | None:
    t = await get_todo(db, todo_id)
    if t is None:
        return None
    updates = data.model_dump(exclude_unset=True)
    body_changed = "body" in updates
    ctype_changed = "content_type" in updates
    if "status" in updates and updates["status"] == STATUS_DONE and t.status != STATUS_DONE:
        t.completed_at = datetime.now(timezone.utc)
    if "status" in updates and updates["status"] == STATUS_PENDING and t.status == STATUS_DONE:
        t.completed_at = None
    for k, v in updates.items():
        setattr(t, k, v)
    # Re-render html if body or type changed.
    if body_changed or ctype_changed:
        t.body_html = _render_html(t.content_type, t.body)
    await db.commit()
    await db.refresh(t)
    return t


async def delete_todo(db: AsyncSession, todo_id: int) -> bool:
    t = await get_todo(db, todo_id)
    if t is None:
        return False
    await db.delete(t)
    await db.commit()
    return True


async def toggle_done(db: AsyncSession, todo_id: int) -> Todo | None:
    t = await get_todo(db, todo_id)
    if t is None:
        return None
    if t.status == STATUS_DONE:
        t.status = STATUS_PENDING
        t.completed_at = None
    else:
        t.status = STATUS_DONE
        t.completed_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(t)
    return t
