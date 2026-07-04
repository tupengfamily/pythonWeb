"""
Creates all base tables for personal-hub MVP.

Idempotent: uses raw SQL with CREATE TABLE IF NOT EXISTS so a partial-failure
restart can resume safely (MySQL DDL is non-transactional).

Note on CREATE INDEX: MySQL 8.0 does NOT support `CREATE INDEX IF NOT EXISTS`
syntax (unlike CREATE TABLE IF NOT EXISTS). Both Alembic's op.create_index and
SQLAlchemy's CreateIndex(if_not_exists=True) compile to that unsupported form
on the MySQL dialect. So we explicitly probe information_schema.STATISTICS
before issuing CREATE INDEX, via the create_index_if_missing helper below.
"""
from typing import Sequence, Union

from alembic import op
from sqlalchemy import inspect as sa_inspect

revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def create_index_if_missing(index_name: str, table_name: str, columns: list[str]) -> None:
    """Create an index only if it doesn't already exist.

    MySQL 8.0 lacks `CREATE INDEX IF NOT EXISTS`, so we check
    information_schema.STATISTICS via SQLAlchemy's inspector.
    Safe to call repeatedly: a no-op when the index already exists.
    """
    bind = op.get_bind()
    inspector = sa_inspect(bind)
    existing = {idx["name"] for idx in inspector.get_indexes(table_name)}
    if index_name in existing:
        return
    op.create_index(index_name, table_name, columns)


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER NOT NULL AUTO_INCREMENT,
            username VARCHAR(64) NOT NULL,
            password_hash VARCHAR(255) NOT NULL,
            refresh_token_jti VARCHAR(64),
            created_at DATETIME NOT NULL DEFAULT (now()),
            updated_at DATETIME NOT NULL DEFAULT (now()),
            PRIMARY KEY (id),
            UNIQUE KEY uq_users_username (username)
        ) ENGINE=InnoDB CHARSET=utf8mb4
    """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS sites (
            id INTEGER NOT NULL AUTO_INCREMENT,
            name VARCHAR(64) NOT NULL,
            url VARCHAR(2048) NOT NULL,
            icon VARCHAR(512),
            description TEXT,
            category VARCHAR(64) NOT NULL DEFAULT '默认',
            sort_order INTEGER NOT NULL DEFAULT 0,
            created_at DATETIME NOT NULL DEFAULT (now()),
            updated_at DATETIME NOT NULL DEFAULT (now()),
            deleted_at DATETIME,
            PRIMARY KEY (id)
        ) ENGINE=InnoDB CHARSET=utf8mb4
    """)
    # Note: ix_sites_url removed — full VARCHAR(2048) url exceeds MySQL's
    # 3072-byte key length. Application layer enforces uniqueness among
    # non-deleted rows.
    create_index_if_missing("ix_sites_category", "sites", ["category"])

    op.execute("""
        CREATE TABLE IF NOT EXISTS sources (
            id INTEGER NOT NULL AUTO_INCREMENT,
            plugin_id VARCHAR(64) NOT NULL,
            `key` VARCHAR(64) NOT NULL,
            name VARCHAR(128) NOT NULL,
            type VARCHAR(16) NOT NULL,
            config JSON NOT NULL,
            enabled TINYINT(1) NOT NULL DEFAULT 0,
            refresh_interval_seconds INTEGER NOT NULL DEFAULT 0,
            last_fetched_at DATETIME,
            last_status VARCHAR(16) NOT NULL DEFAULT 'never',
            last_error TEXT,
            scheduler_job_id VARCHAR(64),
            created_at DATETIME NOT NULL DEFAULT (now()),
            updated_at DATETIME NOT NULL DEFAULT (now()),
            PRIMARY KEY (id),
            UNIQUE KEY ix_sources_plugin_key (plugin_id, `key`)
        ) ENGINE=InnoDB CHARSET=utf8mb4
    """)
    create_index_if_missing("ix_sources_plugin_id", "sources", ["plugin_id"])

    op.execute("""
        CREATE TABLE IF NOT EXISTS articles (
            id BIGINT NOT NULL AUTO_INCREMENT,
            source_id INTEGER NOT NULL,
            plugin_id VARCHAR(64) NOT NULL,
            title VARCHAR(512) NOT NULL,
            url VARCHAR(2048) NOT NULL,
            cover VARCHAR(1024),
            summary TEXT,
            heat INTEGER NOT NULL DEFAULT 0,
            `rank` INTEGER NOT NULL DEFAULT 0,
            author VARCHAR(128),
            published_at DATETIME,
            fetched_at DATETIME NOT NULL DEFAULT (now()),
            hash VARCHAR(64) NOT NULL,
            extra JSON NOT NULL,
            PRIMARY KEY (id),
            UNIQUE KEY ix_articles_source_hash (source_id, hash)
        ) ENGINE=InnoDB CHARSET=utf8mb4
    """)
    create_index_if_missing("ix_articles_source_id", "articles", ["source_id"])
    create_index_if_missing("ix_articles_plugin_id", "articles", ["plugin_id"])
    create_index_if_missing("ix_articles_plugin_fetched", "articles", ["plugin_id", "fetched_at"])
    create_index_if_missing("ix_articles_fetched_at", "articles", ["fetched_at"])

    op.execute("""
        CREATE TABLE IF NOT EXISTS plugins (
            id VARCHAR(64) NOT NULL,
            name VARCHAR(128) NOT NULL,
            icon VARCHAR(16) NOT NULL DEFAULT '📦',
            description TEXT,
            layout VARCHAR(32) NOT NULL,
            columns JSON NOT NULL,
            refresh JSON NOT NULL,
            enabled TINYINT(1) NOT NULL DEFAULT 1,
            sort_order INTEGER NOT NULL DEFAULT 0,
            version VARCHAR(32) NOT NULL DEFAULT '1.0.0',
            source_yaml TEXT,
            created_at DATETIME NOT NULL DEFAULT (now()),
            updated_at DATETIME NOT NULL DEFAULT (now()),
            PRIMARY KEY (id)
        ) ENGINE=InnoDB CHARSET=utf8mb4
    """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS game_meta (
            id VARCHAR(64) NOT NULL,
            name VARCHAR(128) NOT NULL,
            description TEXT,
            icon VARCHAR(16) NOT NULL DEFAULT '🎮',
            category VARCHAR(32) NOT NULL DEFAULT 'other',
            path VARCHAR(255) NOT NULL,
            enabled TINYINT(1) NOT NULL DEFAULT 1,
            sort_order INTEGER NOT NULL DEFAULT 0,
            version VARCHAR(32) NOT NULL DEFAULT '1.0.0',
            installed_at DATETIME NOT NULL DEFAULT (now()),
            PRIMARY KEY (id)
        ) ENGINE=InnoDB CHARSET=utf8mb4
    """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            `key` VARCHAR(64) NOT NULL,
            value JSON NOT NULL,
            updated_at DATETIME NOT NULL DEFAULT (now()),
            PRIMARY KEY (`key`)
        ) ENGINE=InnoDB CHARSET=utf8mb4
    """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS fetch_tasks (
            id INTEGER NOT NULL AUTO_INCREMENT,
            source_id INTEGER NOT NULL,
            status VARCHAR(16) NOT NULL DEFAULT 'pending',
            started_at DATETIME,
            finished_at DATETIME,
            success_count INTEGER NOT NULL DEFAULT 0,
            inserted_count INTEGER NOT NULL DEFAULT 0,
            updated_count INTEGER NOT NULL DEFAULT 0,
            error_message TEXT,
            created_at DATETIME NOT NULL DEFAULT (now()),
            PRIMARY KEY (id)
        ) ENGINE=InnoDB CHARSET=utf8mb4
    """)
    create_index_if_missing("ix_fetch_tasks_source_id", "fetch_tasks", ["source_id"])
    create_index_if_missing("ix_fetch_tasks_status", "fetch_tasks", ["status"])


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS fetch_tasks")
    op.execute("DROP TABLE IF EXISTS settings")
    op.execute("DROP TABLE IF EXISTS game_meta")
    op.execute("DROP TABLE IF EXISTS plugins")
    op.execute("DROP TABLE IF EXISTS articles")
    op.execute("DROP TABLE IF EXISTS sources")
    op.execute("DROP TABLE IF EXISTS sites")
    op.execute("DROP TABLE IF EXISTS users")