"""Explore API — POI CRUD + distance query + Gaode sync + search + route."""

import logging
from typing import Any, Literal

import httpx
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.core.db import DbSession
from app.core.deps import CurrentUser
from app.fetchers.gaode import GaodeAroundFetcher
from app.schemas.explore import (
    POICreate,
    POIList,
    POIResponse,
    POIUpdate,
    SyncFromGaodeRequest,
)
from app.services import poi_service

logger = logging.getLogger(__name__)
router = APIRouter()


def _to_resp(p: Any, distance_km: float | None = None) -> POIResponse:
    lat = float(p.lat)
    lng = float(p.lng)
    return POIResponse(
        id=p.id,
        name=p.name,
        category=p.category,
        lat=lat,
        lng=lng,
        address=p.address,
        source_id=p.source_id,
        source_url=p.source_url,
        tags=list(p.tags or []),
        extra=dict(p.extra or {}),
        distance_km=distance_km
        if distance_km is not None
        else getattr(p, "_distance_km", None),
        map_url=poi_service.build_amap_marker_url(lat, lng, p.name),
        created_at=p.created_at,
        updated_at=p.updated_at,
    )


@router.get("/pois", response_model=POIList)
async def list_pois(
    user: CurrentUser,
    db: DbSession,
    lat: float | None = Query(None, ge=-90, le=90),
    lng: float | None = Query(None, ge=-180, le=180),
    radius_km: float | None = Query(None, gt=0, le=50),
    category: str | None = Query(None, max_length=64),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
):
    rows, total = await poi_service.list_pois(
        db,
        lat=lat,
        lng=lng,
        radius_km=radius_km,
        category=category,
        page=page,
        page_size=page_size,
    )
    items = [_to_resp(p) for p in rows]
    return POIList(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        has_more=page * page_size < total,
    )


@router.get("/pois/{poi_id}", response_model=POIResponse)
async def get_poi(poi_id: int, user: CurrentUser, db: DbSession):
    p = await poi_service.get_poi(db, poi_id)
    if p is None:
        raise HTTPException(404, f"poi {poi_id} not found")
    return _to_resp(p)


@router.post("/pois", response_model=POIResponse, status_code=201)
async def create_poi(body: POICreate, user: CurrentUser, db: DbSession):
    p = await poi_service.create_poi(db, body.model_dump())
    return _to_resp(p)


@router.patch("/pois/{poi_id}", response_model=POIResponse)
async def update_poi(poi_id: int, body: POIUpdate, user: CurrentUser, db: DbSession):
    p = await poi_service.update_poi(db, poi_id, body.model_dump(exclude_unset=True))
    if p is None:
        raise HTTPException(404, f"poi {poi_id} not found")
    return _to_resp(p)


@router.delete("/pois/{poi_id}", status_code=204)
async def delete_poi(poi_id: int, user: CurrentUser, db: DbSession):
    ok = await poi_service.delete_poi(db, poi_id)
    if not ok:
        raise HTTPException(404, f"poi {poi_id} not found")
    return None


@router.post("/pois/sync-from-gaode")
async def sync_from_gaode(
    body: SyncFromGaodeRequest, user: CurrentUser, db: DbSession
):
    """Run a Gaode around-search and upsert the results into the pois table.
    Returns counters for the UI to show "已新增 N / 已更新 M"."""
    fetcher = GaodeAroundFetcher()
    items = await fetcher.fetch(
        {
            "keywords": body.keywords,
            "center_lat": body.lat,
            "center_lng": body.lng,
            "radius_km": body.radius_km,
            "page_size": body.page_size,
        }
    )

    added = 0
    updated = 0
    for it in items:
        ex = it.extra or {}
        before = await poi_service.get_poi_by_external_id(
            db, ex.get("source_id") or ""
        ) if ex.get("source_id") else None
        await poi_service.upsert_poi_from_external(
            db,
            name=it.title,
            lat=ex.get("lat"),
            lng=ex.get("lng"),
            category=ex.get("category", body.category),
            address=ex.get("address"),
            source_id=ex.get("source_id"),
            source_url=it.url or None,
            tags=[ex.get("keyword")] if ex.get("keyword") else [],
            extra={"typecode": ex.get("typecode"), "tel": ex.get("tel")},
        )
        if before is None:
            added += 1
        else:
            updated += 1

    return {"added": added, "updated": updated, "fetched": len(items)}


# ====== POI search (one-off keyword query, not persisted) ======

class SearchRequest(BaseModel):
    keyword: str = Field(min_length=1, max_length=80)
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    radius_km: float = Field(default=3.0, gt=0, le=50)
    page_size: int = Field(default=20, ge=1, le=25)


@router.post("/pois/search")
async def search_pois(body: SearchRequest, user: CurrentUser, db: DbSession):
    """One-off search via AMap place/text. Does NOT persist results —
    the caller (frontend) is expected to call this when the user
    types a keyword and presses Enter, and the returned POIs are
    shown as transient results in the right pane.
    """
    fetcher = GaodeAroundFetcher()
    items = await fetcher.fetch(
        {
            "keywords": [body.keyword],
            "center_lat": body.lat,
            "center_lng": body.lng,
            "radius_km": body.radius_km,
            "page_size": body.page_size,
        }
    )
    # Build lightweight POI-like dicts (don't persist).
    out: list[dict[str, Any]] = []
    for it in items:
        ex = it.extra or {}
        lat = ex.get("lat")
        lng = ex.get("lng")
        if lat is None or lng is None:
            continue
        out.append(
            {
                "id": -1,  # transient id
                "name": it.title,
                "category": ex.get("category", "其他"),
                "lat": lat,
                "lng": lng,
                "address": ex.get("address") or "",
                "source_id": ex.get("source_id"),
                "source_url": it.url or None,
                "tags": [ex.get("keyword")] if ex.get("keyword") else [],
                "extra": {"typecode": ex.get("typecode"), "tel": ex.get("tel")},
                "distance_km": None,
                "map_url": poi_service.build_amap_marker_url(lat, lng, it.title),
                "created_at": None,
                "updated_at": None,
            }
        )
    return {"items": out, "total": len(out)}


# ====== Route between two coordinates (walking / driving / transit) ======

class RouteRequest(BaseModel):
    from_lat: float = Field(ge=-90, le=90)
    from_lng: float = Field(ge=-180, le=180)
    to_lat: float = Field(ge=-90, le=90)
    to_lng: float = Field(ge=-180, le=180)
    mode: Literal["walking", "driving", "transit"] = "walking"


@router.post("/route")
async def get_route(body: RouteRequest, user: CurrentUser):
    """Call the AMap direction/v3 endpoint and return a decoded
    polyline plus distance/duration. Server-side proxying avoids CORS
    issues from the browser and keeps the API key off the client."""
    settings = get_settings()
    if not settings.amap_rest_key:
        raise HTTPException(
            500,
            "高德 API Key 未配置 (AMAP_REST_KEY)",
        )
    if body.mode == "transit":
        url = "https://restapi.amap.com/v3/direction/transit/integrated"
        params = {
            "key": settings.amap_rest_key,
            "origin": f"{body.from_lng},{body.from_lat}",
            "destination": f"{body.to_lng},{body.to_lat}",
            "city": "010",  # Beijing adcode as default; ideally call /config
            "output": "json",
        }
    else:
        suffix = "walking" if body.mode == "walking" else "driving"
        url = f"https://restapi.amap.com/v3/direction/{suffix}"
        params = {
            "key": settings.amap_rest_key,
            "origin": f"{body.from_lng},{body.from_lat}",
            "destination": f"{body.to_lng},{body.to_lat}",
            "output": "json",
        }

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPError as e:
        raise HTTPException(502, f"高德路径规划失败: {e}")

    if str(data.get("status")) != "1":
        raise HTTPException(502, f"高德路径规划错误: {data.get('info')}")

    # Walk `path` -> `steps` -> `polyline` (encoded) and decode to [lng, lat] pairs.
    path: list[tuple[float, float]] = []
    distance_m = 0
    duration_s = 0

    if body.mode == "transit":
        # Transit returns different shape — `route.origin → destination` with
        # nested `segments[].walking.bus.steps[].polyline`.
        for route in (data.get("route") or {}).get("transits") or []:
            distance_m += int(route.get("distance") or 0)
            duration_s += int(route.get("duration") or 0)
            for seg in route.get("segments") or []:
                for step in (seg.get("walking") or {}).get("steps") or []:
                    path.extend(_decode_polyline(step.get("polyline") or ""))
                for step in (seg.get("bus") or {}).get("buslines") or []:
                    path.extend(_decode_polyline(step.get("polyline") or ""))
            if path:
                break
    else:
        route = (data.get("route") or {})
        for step in route.get("paths") or []:
            distance_m += int(step.get("distance") or 0)
            duration_s += int(step.get("duration") or 0)
            path.extend(_decode_polyline(step.get("polyline") or ""))

    return {
        "polyline": path,
        "distance_m": distance_m,
        "duration_s": duration_s,
    }


def _decode_polyline(s: str) -> list[tuple[float, float]]:
    """Decode an AMap polyline string.

    AMap's `direction/v3` walking + driving + transit responses use
    the simple form: a single string of `lng,lat;lng,lat;...` pairs
    separated by `;`. (Not Google's encoded polyline — that algo
    expects semicolon-delimited `lat,lng` integer pairs that are not
    what AMap sends back.)
    """
    if not s:
        return []
    out: list[tuple[float, float]] = []
    for pair in s.split(";"):
        pair = pair.strip()
        if not pair:
            continue
        if "," not in pair:
            continue
        lng_str, lat_str = pair.split(",", 1)
        try:
            out.append((float(lng_str), float(lat_str)))
        except ValueError:
            continue
    return out
