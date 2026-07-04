"""add todos table

Revision ID: 0003_add_todos
Revises: 0002_add_pois
Create Date: 2026-07-04 19:00:00

Adds the `todos` table backing the new todo capability with rich-text /
markdown / plain / code content types. See model + schemas for column
semantics. Idempotent (CREATE TABLE IF NOT EXISTS / indexes via the
same helper used in 0001).
"""
from typing import Sequence, Union

from alembic import op
from sqlalchemy import inspect as sa_inspect

revision: str = "0003_add_todos"
down_revision: Union[str, None] = "0002_add_pois"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def create_index_if_missing(index_name: str, table_name: str, columns: list[str]) -> None:
    bind = op.get_bind()
    inspector = sa_inspect(bind)
    existing = {idx["name"] for idx in inspector.get_indexes(table_name)}
    if index_name in existing:
        return
    op.create_index(index_name, table_name, columns)


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS todos (
            id INTEGER NOT NULL AUTO_INCREMENT,
            title VARCHAR(255) NOT NULL,
            content_type VARCHAR(16) NOT NULL DEFAULT 'plain',
            body TEXT,
            body_html TEXT,
            body_json JSON,
            status VARCHAR(16) NOT NULL DEFAULT 'pending',
            priority VARCHAR(16) NOT NULL DEFAULT 'normal',
            category VARCHAR(64) NOT NULL DEFAULT '默认',
            tags JSON NOT NULL,
            code_language VARCHAR(32),
            due_at VARCHAR(32),
            sort_order INTEGER NOT NULL DEFAULT 0,
            created_at DATETIME NOT NULL DEFAULT (now()),
            updated_at DATETIME NOT NULL DEFAULT (now()),
            completed_at DATETIME,
            PRIMARY KEY (id)
        ) ENGINE=InnoDB CHARSET=utf8mb4
    """)
    create_index_if_missing("ix_todos_status_priority", "todos", ["status", "priority"])
    create_index_if_missing("ix_todos_category", "todos", ["category"])


def downgrade() -> None:
    op.drop_index("ix_todos_category", table_name="todos")
    op.drop_index("ix_todos_status_priority", table_name="todos")
    op.drop_table("todos")
