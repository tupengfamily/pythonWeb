"""add game_saves table for per-user mid-game state persistence

Revision ID: 0006_game_saves
Revises: 0005_hot_news_spotlight
Create Date: 2026-07-05 14:00:00

Single polymorphic table for all game state — opaque JSON blob per
(user_id, game_slug). One save per (user, game) enforced by UNIQUE
constraint; PUT /games/saves/{slug} upserts.

Why polymorphic: saves are uniformly opaque; we never query across games
for analytics; all three games (2048, gomoku, go) share the same
lifecycle (one save per user, overwrite on save).

Why no FK to users: this is a single-admin app (see project memory
"personal-hub builder"). The user-scoping is enforced at the API layer
via JWT-derived CurrentUser, not at the schema layer. Matches the
pragmatic style of `todos` and `sites`.
"""
from typing import Sequence, Union

from alembic import op
from sqlalchemy import inspect as sa_inspect

revision: str = "0006_game_saves"
down_revision: Union[str, None] = "0005_hot_news_spotlight"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def create_index_if_missing(index_name: str, table_name: str, columns: list[str]) -> None:
    """Same helper as 0001_initial.py — MySQL 8.0 lacks CREATE INDEX IF NOT EXISTS."""
    bind = op.get_bind()
    inspector = sa_inspect(bind)
    existing = {idx["name"] for idx in inspector.get_indexes(table_name)}
    if index_name in existing:
        return
    op.create_index(index_name, table_name, columns)


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS game_saves (
            id INTEGER NOT NULL AUTO_INCREMENT,
            user_id INTEGER NOT NULL,
            game_slug VARCHAR(64) NOT NULL,
            mode VARCHAR(16),
            difficulty VARCHAR(16),
            state_json JSON NOT NULL,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            PRIMARY KEY (id),
            UNIQUE KEY uq_game_saves_user_slug (user_id, game_slug)
        ) ENGINE=InnoDB CHARSET=utf8mb4
    """)
    # Secondary index on user_id alone — speeds up the list-saves query.
    create_index_if_missing("ix_game_saves_user_id", "game_saves", ["user_id"])


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS game_saves")