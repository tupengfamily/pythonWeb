"""add is_favorited + embed_mode to sites

Revision ID: 0004_site_favorite_embed
Revises: 0003_add_todos
Create Date: 2026-07-04 21:00:00

Adds two columns to `sites`:
  - is_favorited: BOOLEAN, surfaced as a "loved" subset in the sidebar
  - embed_mode:   VARCHAR(8), 'new_tab' (default) or 'iframe'

The columns are non-destructive (default values supplied) so the
upgrade is a no-op for existing rows.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0004_site_favorite_embed"
down_revision: Union[str, None] = "0003_add_todos"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "sites",
        sa.Column(
            "is_favorited",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )
    op.add_column(
        "sites",
        sa.Column(
            "embed_mode",
            sa.String(length=8),
            nullable=False,
            server_default=sa.text("'new_tab'"),
        ),
    )
    op.create_index(
        "ix_sites_is_favorited",
        "sites",
        ["is_favorited"],
    )


def downgrade() -> None:
    op.drop_index("ix_sites_is_favorited", table_name="sites")
    op.drop_column("sites", "embed_mode")
    op.drop_column("sites", "is_favorited")
