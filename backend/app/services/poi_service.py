"""POI service — CRUD + Haversine distance query + Gaode sync helpers."""

import logging
import math
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.poi import POI

logger = logging.getLogger(__name__)


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance between two WGS-84 coordinates in kilometers."""
    r = 6371.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return r * c


def build_amap_marker_url(lat: float, lng: float, name: str) -> str:
    """Return a universal-amap 'open in Amap' URL for the given marker."""
    from urllib.parse import quote
    return f"https://uri.amap.com/marker?position={lng},{lat}&name={quote(name)}&src=personal-hub&coordinate=gaode&callnative=1"


def _to_dict(p: POI) -> dict[str, Any]:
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
        "created_at": p.created_at.isoformat() if p.created_at else None,
        "updated_at": p.updated_at.isoformat() if p.updated_at else None,
    }


async def list_pois(
    db: AsyncSession,
    *,
    lat: float | None = None,
    lng: float | None = None,
    radius_km: float | None = None,
    category: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[POI], int]:
    """List POIs, optionally filtering by category and a great-circle
    radius around (lat, lng). When lat/lng are provided the response is
    ordered by distance ascending and each POI has its `distance_km`
    attribute populated (in-memory)."""
    stmt = select(POI)
    if category:
        stmt = stmt.where(POI.category == category)
    rows = (await db.execute(stmt)).scalars().all()

    # In-memory distance filter (small dataset — explore uses pre-filtered
    # bounding box on the frontend; service stays simple and correct).
    if lat is not None and lng is not None:
        scored: list[tuple[POI, float]] = []
        for p in rows:
            d = haversine_km(lat, lng, float(p.lat), float(p.lng))
            if radius_km is not None and d > radius_km:
                continue
            scored.append((p, d))
        scored.sort(key=lambda x: x[1])
        # Annotate distance for response shaping.
        for p, d in scored:
            setattr(p, "_distance_km", d)
        rows = [p for p, _ in scored]

    total = len(rows)
    start = (page - 1) * page_size
    page_rows = rows[start : start + page_size]
    return page_rows, total


async def get_poi(db: AsyncSession, poi_id: int) -> POI | None:
    res = await db.execute(select(POI).where(POI.id == poi_id))
    return res.scalar_one_or_none()


async def get_poi_by_external_id(
    db: AsyncSession, external_id: str
) -> POI | None:
    """Lookup a POI by its upstream ID (e.g. Gaode's `id` field)."""
    if not external_id:
        return None
    res = await db.execute(select(POI).where(POI.source_id == external_id))
    return res.scalar_one_or_none()


async def create_poi(db: AsyncSession, data: dict[str, Any]) -> POI:
    p = POI(**data)
    db.add(p)
    await db.commit()
    await db.refresh(p)
    return p


async def update_poi(db: AsyncSession, poi_id: int, data: dict[str, Any]) -> POI | None:
    p = await get_poi(db, poi_id)
    if p is None:
        return None
    for k, v in data.items():
        if v is not None:
            setattr(p, k, v)
    await db.commit()
    await db.refresh(p)
    return p


async def delete_poi(db: AsyncSession, poi_id: int) -> bool:
    p = await get_poi(db, poi_id)
    if p is None:
        return False
    await db.delete(p)
    await db.commit()
    return True


async def upsert_poi_from_external(
    db: AsyncSession,
    *,
    name: str,
    lat: float,
    lng: float,
    category: str,
    address: str | None = None,
    source_id: str | None = None,
    source_url: str | None = None,
    tags: list[str] | None = None,
    extra: dict[str, Any] | None = None,
) -> POI:
    """Insert or update a POI keyed by (source_id, name). Used by the Gaode
    sync job; deterministic keying avoids duplicates on repeated syncs."""
    key_name = name
    if source_id:
        result = await db.execute(
            select(POI).where(POI.source_id == source_id, POI.name == key_name)
        )
    else:
        # No source: dedupe by name+coord within ~50m.
        result = await db.execute(select(POI).where(POI.name == key_name))
    existing = result.scalar_one_or_none()

    if existing is not None:
        # If coord is within 50m, treat as same; else insert new.
        if haversine_km(float(existing.lat), float(existing.lng), lat, lng) < 0.05:
            existing.category = category or existing.category
            existing.address = address or existing.address
            if tags:
                existing.tags = tags
            if extra:
                existing.extra = {**(existing.extra or {}), **extra}
            await db.commit()
            await db.refresh(existing)
            return existing

    p = POI(
        name=name,
        category=category or "其他",
        lat=lat,
        lng=lng,
        address=address,
        source_id=source_id,
        source_url=source_url,
        tags=tags or [],
        extra=extra or {},
    )
    db.add(p)
    await db.commit()
    await db.refresh(p)
    return p
