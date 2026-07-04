"""Site service — CRUD, soft-delete, bulk reorder."""

from collections import defaultdict
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models.site import Site


async def list_sites(db, category: str | None = None) -> list[Site]:
    stmt = select(Site).where(Site.deleted_at.is_(None))
    if category:
        stmt = stmt.where(Site.category == category)
    stmt = stmt.order_by(Site.sort_order.asc(), Site.created_at.desc())
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_site(db, site_id: int) -> Site | None:
    return (
        await db.execute(
            select(Site).where(Site.id == site_id, Site.deleted_at.is_(None))
        )
    ).scalar_one_or_none()


async def create_site(db, payload: dict) -> Site:
    site = Site(**payload)
    db.add(site)
    try:
        await db.commit()
    except IntegrityError as e:
        await db.rollback()
        raise HTTPException(409, f"Site URL already exists: {e}")
    await db.refresh(site)
    return site


async def update_site(db, site_id: int, payload: dict) -> Site:
    site = await get_site(db, site_id)
    if site is None:
        raise HTTPException(404, "Site not found")
    for k, v in payload.items():
        setattr(site, k, v)
    await db.commit()
    await db.refresh(site)
    return site


async def soft_delete_site(db, site_id: int) -> None:
    site = await get_site(db, site_id)
    if site is None:
        raise HTTPException(404, "Site not found")
    site.deleted_at = datetime.now(timezone.utc)
    await db.commit()


async def reorder_sites(db, items: list[dict]) -> int:
    """items: [{id, sort_order}, ...]"""
    updated = 0
    ids = [it["id"] for it in items]
    if not ids:
        return 0
    rows = (
        await db.execute(select(Site).where(Site.id.in_(ids), Site.deleted_at.is_(None)))
    ).scalars().all()
    by_id = {s.id: s for s in rows}
    for it in items:
        s = by_id.get(it["id"])
        if s:
            s.sort_order = it["sort_order"]
            updated += 1
    await db.commit()
    return updated


async def list_grouped_by_category(db) -> list[dict]:
    """Return list of {category, sites: [...]}."""
    sites = await list_sites(db)
    groups: dict[str, list[Site]] = defaultdict(list)
    for s in sites:
        groups[s.category].append(s)
    return [{"category": cat, "sites": ss} for cat, ss in groups.items()]