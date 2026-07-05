"""add consecutive_failures + fallback_enabled to sources; slow hot-news to 3600s

Revision ID: 0005_hot_news_spotlight
Revises: 0004_site_favorite_embed
Create Date: 2026-07-05 09:30:00

Two-part migration for the hot-news-spotlight change:

1. Source gets two new columns for the failure / fallback decision:
   - consecutive_failures INT NOT NULL DEFAULT 0
   - fallback_enabled    BOOLEAN NOT NULL DEFAULT 1

   Both have server-side defaults so the upgrade is non-destructive for
   existing rows.

2. Backfill: any Source row belonging to the hot-news plugin with a
   non-3600 refresh interval is bumped to 3600. This matches the design
   decision to slow hot-news from 30 min → 1 h. The override is
   unconditional (per design.md D5); operators who want a different
   interval can change it again after the migration runs.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0005_hot_news_spotlight"
down_revision: Union[str, None] = "0004_site_favorite_embed"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "sources",
        sa.Column(
            "consecutive_failures",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )
    op.add_column(
        "sources",
        sa.Column(
            "fallback_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("1"),
        ),
    )
    # Slow hot-news: 1800s → 3600s. Per design.md D5 this overrides any
    # manual edit — accept the override in v1.
    op.execute(
        "UPDATE sources SET refresh_interval_seconds = 3600 "
        "WHERE plugin_id = 'hot-news' AND refresh_interval_seconds != 3600"
    )


def downgrade() -> None:
    op.drop_column("sources", "fallback_enabled")
    op.drop_column("sources", "consecutive_failures")
    # No downgrade for the refresh interval — best-effort restore would
    # be unsafe (we don't know which rows were touched by the user).