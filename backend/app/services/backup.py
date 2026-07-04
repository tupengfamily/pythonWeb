"""Backup service — export/import/preview for portable JSON backup."""

import hashlib
import json
import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.article import Article
from app.models.game import GameMeta
from app.models.plugin import Plugin
from app.models.poi import POI
from app.models.setting import Setting
from app.models.site import Site
from app.models.source import Source
from app.models.todo import Todo

logger = logging.getLogger(__name__)
settings = get_settings()

BACKUP_VERSION = "1.0.0"
ARTICLE_EXPORT_LIMIT = 10000


def _serialize(obj: Any) -> Any:
    """Recursively convert datetimes to ISO strings."""
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, dict):
        return {k: _serialize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_serialize(x) for x in obj]
    return obj


def _canonical_json(payload: dict[str, Any]) -> str:
    """Stable JSON serialization for checksum."""
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _compute_checksum(payload: dict[str, Any]) -> str:
    canonical = _canonical_json(payload)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


async def export_data(db: AsyncSession) -> dict[str, Any]:
    """Aggregate all user data into a single JSON-ready dict."""
    sites = (
        await db.execute(select(Site).where(Site.deleted_at.is_(None)))
    ).scalars().all()
    sources = (await db.execute(select(Source))).scalars().all()
    plugins = (await db.execute(select(Plugin))).scalars().all()
    games = (await db.execute(select(GameMeta))).scalars().all()
    settings_rows = (await db.execute(select(Setting))).scalars().all()
    articles = (
        await db.execute(
            select(Article).order_by(Article.fetched_at.desc()).limit(ARTICLE_EXPORT_LIMIT)
        )
    ).scalars().all()
    pois = (await db.execute(select(POI))).scalars().all()
    todos = (await db.execute(select(Todo))).scalars().all()

    payload = {
        "schema_version": BACKUP_VERSION,
        "app_version": settings.app_version,
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "sites": [_serialize(_site_to_dict(s)) for s in sites],
        "sources": [_serialize(_source_to_dict(s)) for s in sources],
        "plugins": [_serialize(_plugin_to_dict(p)) for p in plugins],
        "game_meta": [_serialize(_game_to_dict(g)) for g in games],
        "settings": {s.key: _serialize(s.value) for s in settings_rows},
        "articles": [_serialize(_article_to_dict(a)) for a in articles],
        "pois": [_serialize(_poi_to_dict(p)) for p in pois],
        "todos": [_serialize(_todo_to_dict(t)) for t in todos],
    }
    payload["payload_checksum"] = _compute_checksum(payload)
    return payload


def _site_to_dict(s: Site) -> dict:
    return {
        "id": s.id, "name": s.name, "url": s.url, "icon": s.icon,
        "description": s.description, "category": s.category,
        "sort_order": s.sort_order, "created_at": s.created_at,
        "updated_at": s.updated_at,
    }


def _source_to_dict(s: Source) -> dict:
    return {
        "id": s.id, "plugin_id": s.plugin_id, "key": s.key, "name": s.name,
        "type": s.type, "config": s.config, "enabled": s.enabled,
        "refresh_interval_seconds": s.refresh_interval_seconds,
    }


def _plugin_to_dict(p: Plugin) -> dict:
    return {
        "id": p.id, "name": p.name, "icon": p.icon, "description": p.description,
        "layout": p.layout, "columns": p.columns, "refresh": p.refresh,
        "enabled": p.enabled, "sort_order": p.sort_order, "version": p.version,
    }


def _game_to_dict(g: GameMeta) -> dict:
    return {
        "id": g.id, "name": g.name, "description": g.description, "icon": g.icon,
        "category": g.category, "path": g.path, "enabled": g.enabled,
        "sort_order": g.sort_order, "version": g.version,
    }


def _article_to_dict(a: Article) -> dict:
    return {
        "source_id": a.source_id, "plugin_id": a.plugin_id, "title": a.title,
        "url": a.url, "cover": a.cover, "summary": a.summary,
        "heat": a.heat, "rank": a.rank, "author": a.author,
        "published_at": a.published_at, "fetched_at": a.fetched_at,
        "hash": a.hash, "extra": a.extra,
    }


def _poi_to_dict(p: POI) -> dict:
    return {
        "id": p.id,
        "name": p.name,
        "category": p.category,
        "lat": float(p.lat),
        "lng": float(p.lng),
        "address": p.address,
        "source_id": p.source_id,
        "source_url": p.source_url,
        "tags": list(p.tags or []),
        "extra": dict(p.extra or {}),
        "created_at": p.created_at,
        "updated_at": p.updated_at,
    }


def _todo_to_dict(t: Todo) -> dict:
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


async def preview_import(db: AsyncSession, data: dict[str, Any]) -> dict[str, Any]:
    """Diff without writing."""
    result: dict[str, Any] = {}
    # Sites
    existing_sites = {
        s.url: s for s in (await db.execute(select(Site))).scalars().all()
    }
    sites_payload = data.get("sites", [])
    sites_added = sum(1 for s in sites_payload if s["url"] not in existing_sites)
    sites_updated = len(sites_payload) - sites_added
    sites_skipped = sum(1 for s in sites_payload if s["url"] in existing_sites and _site_url_changed(existing_sites[s["url"]], s))
    result["sites"] = {"added": sites_added, "updated": sites_updated - sites_skipped, "skipped": sites_skipped}

    # Sources
    existing_sources = {
        (s.plugin_id, s.key): s
        for s in (await db.execute(select(Source))).scalars().all()
    }
    src_payload = data.get("sources", [])
    src_added = sum(1 for s in src_payload if (s["plugin_id"], s["key"]) not in existing_sources)
    result["sources"] = {"added": src_added, "updated": len(src_payload) - src_added}

    # Articles
    result["articles"] = {"count": len(data.get("articles", []))}

    return result


def _site_url_changed(existing: Site, payload: dict) -> bool:
    return existing.name != payload.get("name") or existing.url != payload.get("url")


async def import_data(db: AsyncSession, data: dict[str, Any]) -> dict[str, Any]:
    """Verify + UPSERT all sections in a single transaction."""
    # Validate
    if "schema_version" not in data:
        raise ValueError("Missing schema_version")
    if "payload_checksum" not in data:
        raise ValueError("Missing payload_checksum")

    incoming_version = data.get("app_version", "0.0.0")
    current = tuple(int(x) for x in settings.app_version.split(".") if x.isdigit())
    incoming = tuple(int(x) for x in incoming_version.split(".") if x.isdigit())

    if incoming > current:
        raise ValueError(
            f"Backup is from a newer app version ({incoming_version}) than "
            f"current ({settings.app_version}); please upgrade first."
        )

    # Verify checksum
    payload_copy = {k: v for k, v in data.items() if k != "payload_checksum"}
    expected = _compute_checksum(payload_copy)
    if expected != data["payload_checksum"]:
        raise ValueError("Checksum mismatch; backup file may be corrupted or tampered.")

    counters: dict[str, dict[str, int]] = {
        "plugins": {"added": 0, "updated": 0},
        "sources": {"added": 0, "updated": 0},
        "sites": {"added": 0, "updated": 0},
        "game_meta": {"added": 0, "updated": 0},
        "articles": {"added": 0, "updated": 0},
        "settings": {"added": 0, "updated": 0},
        "pois": {"added": 0, "updated": 0},
        "todos": {"added": 0, "updated": 0},
    }

    include = set(_parse_include(data))
    if not include:
        include = {
            "plugins", "sources", "sites", "game_meta",
            "articles", "settings", "pois", "todos",
        }

    # Plugins
    if "plugins" in include:
        for p in data.get("plugins", []):
            existing = (
                await db.execute(select(Plugin).where(Plugin.id == p["id"]))
            ).scalar_one_or_none()
            if existing is None:
                db.add(Plugin(**{k: v for k, v in p.items() if k != "id"}))
                counters["plugins"]["added"] += 1
            else:
                for k, v in p.items():
                    if k != "id" and hasattr(existing, k):
                        setattr(existing, k, v)
                counters["plugins"]["updated"] += 1

    # Sources
    if "sources" in include:
        for s in data.get("sources", []):
            existing = (
                await db.execute(
                    select(Source).where(
                        Source.plugin_id == s["plugin_id"], Source.key == s["key"]
                    )
                )
            ).scalar_one_or_none()
            if existing is None:
                db.add(Source(**{k: v for k, v in s.items()}))
                counters["sources"]["added"] += 1
            else:
                for k, v in s.items():
                    if k != "id" and hasattr(existing, k):
                        setattr(existing, k, v)
                counters["sources"]["updated"] += 1

    # Sites
    if "sites" in include:
        for s in data.get("sites", []):
            existing = (
                await db.execute(select(Site).where(Site.url == s["url"]))
            ).scalar_one_or_none()
            if existing is None:
                db.add(Site(**{k: v for k, v in s.items() if k != "id"}))
                counters["sites"]["added"] += 1
            else:
                for k, v in s.items():
                    if k != "id" and k != "url" and hasattr(existing, k):
                        setattr(existing, k, v)
                counters["sites"]["updated"] += 1

    # GameMeta
    if "game_meta" in include:
        for g in data.get("game_meta", []):
            existing = (
                await db.execute(select(GameMeta).where(GameMeta.id == g["id"]))
            ).scalar_one_or_none()
            if existing is None:
                db.add(GameMeta(**g))
                counters["game_meta"]["added"] += 1
            else:
                for k, v in g.items():
                    if k != "id" and k != "installed_at" and hasattr(existing, k):
                        setattr(existing, k, v)
                counters["game_meta"]["updated"] += 1

    # Articles
    if "articles" in include:
        for a in data.get("articles", []):
            existing = (
                await db.execute(
                    select(Article).where(
                        Article.source_id == a["source_id"],
                        Article.hash == a["hash"],
                    )
                )
            ).scalar_one_or_none()
            if existing is None:
                db.add(Article(**a))
                counters["articles"]["added"] += 1
            else:
                for k, v in a.items():
                    if k != "id" and k != "fetched_at" and hasattr(existing, k):
                        setattr(existing, k, v)
                counters["articles"]["updated"] += 1

    # Settings
    if "settings" in include:
        for key, value in (data.get("settings") or {}).items():
            existing = (
                await db.execute(select(Setting).where(Setting.key == key))
            ).scalar_one_or_none()
            if existing is None:
                db.add(Setting(key=key, value=value))
                counters["settings"]["added"] += 1
            else:
                existing.value = value
                counters["settings"]["updated"] += 1

    # POIs — keyed by (source_id, name) so re-imports are idempotent.
    if "pois" in include:
        for p in data.get("pois", []):
            key = (p.get("source_id") or "", p.get("name") or "")
            existing = (
                await db.execute(
                    select(POI).where(
                        POI.source_id == key[0], POI.name == key[1]
                    )
                )
            ).scalar_one_or_none() if key[0] else (
                await db.execute(select(POI).where(POI.name == key[1]))
            ).scalar_one_or_none()
            payload = {k: v for k, v in p.items() if k not in ("id", "created_at", "updated_at")}
            if existing is None:
                db.add(POI(**payload))
                counters["pois"]["added"] += 1
            else:
                for k, v in payload.items():
                    if hasattr(existing, k):
                        setattr(existing, k, v)
                counters["pois"]["updated"] += 1

    # Todos — keyed by id (TODO list — users expect "exact restore"
    # semantics rather than name-dedupe, so re-imports after a wipe
    # should recreate by id).
    if "todos" in include:
        for t in data.get("todos", []):
            existing = (
                await db.execute(select(Todo).where(Todo.id == t.get("id")))
            ).scalar_one_or_none()
            payload = {k: v for k, v in t.items() if k != "id"}
            if existing is None:
                # Re-use the supplied id so subsequent updates target the same row.
                payload["id"] = t["id"]
                db.add(Todo(**payload))
                counters["todos"]["added"] += 1
            else:
                for k, v in payload.items():
                    if hasattr(existing, k):
                        setattr(existing, k, v)
                counters["todos"]["updated"] += 1

    await db.commit()
    return counters


def _parse_include(data: dict[str, Any]) -> list[str]:
    """Read optional `_meta.include` hint — for now we ignore; use param."""
    return []