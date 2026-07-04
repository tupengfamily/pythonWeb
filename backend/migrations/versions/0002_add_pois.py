"""add pois table for explore-around capability

Revision ID: 0002_add_pois
Revises: 0001_initial
Create Date: 2026-07-04 18:00:00

Adds the `pois` table backing the explore-around capability. Indexes on
`category` and `(lat, lng)` support the typical "by category" and
"by coordinate proximity" queries. Uses CREATE TABLE/INDEX IF NOT EXISTS
for safety against partial-restart reruns (consistent with 0001_initial).
"""
from typing import Sequence, Union

from alembic import op
from sqlalchemy import inspect as sa_inspect

revision: str = "0002_add_pois"
down_revision: Union[str, None] = "0001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def create_index_if_missing(index_name: str, table_name: str, columns: list[str]) -> None:
    """Create an index only if it doesn't already exist (MySQL has no
    `CREATE INDEX IF NOT EXISTS` syntax)."""
    bind = op.get_bind()
    inspector = sa_inspect(bind)
    existing = {idx["name"] for idx in inspector.get_indexes(table_name)}
    if index_name in existing:
        return
    op.create_index(index_name, table_name, columns)


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS pois (
            id INTEGER NOT NULL AUTO_INCREMENT,
            name VARCHAR(255) NOT NULL,
            category VARCHAR(64) NOT NULL DEFAULT 'other',
            lat DECIMAL(10, 6) NOT NULL,
            lng DECIMAL(10, 6) NOT NULL,
            address VARCHAR(512),
            source_id VARCHAR(64),
            source_url VARCHAR(2048),
            tags JSON NOT NULL,
            extra JSON NOT NULL,
            created_at DATETIME NOT NULL DEFAULT (now()),
            updated_at DATETIME NOT NULL DEFAULT (now()),
            PRIMARY KEY (id)
        ) ENGINE=InnoDB CHARSET=utf8mb4
    """)
    create_index_if_missing("ix_pois_category", "pois", ["category"])
    create_index_if_missing("ix_pois_lat_lng", "pois", ["lat", "lng"])


def downgrade() -> None:
    op.drop_index("ix_pois_lat_lng", table_name="pois")
    op.drop_index("ix_pois_category", table_name="pois")
    op.drop_table("pois")
