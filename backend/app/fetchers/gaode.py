"""Gaode (高德地图) Around fetcher — query the v3/place/text endpoint for
POIs around a given coordinate. The resulting POIs are returned as
ArticleItem with `lat`/`lng`/`category`/`address` packed into `extra` so
the explore-around renderer can display them on a map.

Note: this fetcher is for the explore-around capability specifically and
is not registered as a generic plugin Source — the explore-around API
calls it directly via SyncFromGaodeRequest.
"""

import logging
from typing import Any

import httpx

from app.core.config import get_settings
from app.fetchers.base import Fetcher
from app.services.article_store import ArticleItem

logger = logging.getLogger(__name__)
settings = get_settings()

# Map of Gaode POI typecode (first 2 chars) to a coarse category label.
# Reference: https://lbs.amap.com/api/webservice/guide/api/search#text
_TYPE_TO_CATEGORY = {
    "01": "餐饮",  # 餐饮服务
    "02": "购物",  # 购物消费
    "03": "休闲",  # 生活服务 / 休闲娱乐
    "04": "景点",  # 体育休闲 / 风景名胜
    "05": "住宿",  # 住宿服务
    "06": "购物",  # 购物消费(汽车)
    "07": "生活",  # 生活服务
    "08": "服务",  # 公共设施
    "09": "服务",  # 医药保健
    "10": "景点",  # 商务住宅 / 风景名胜
    "11": "景点",  # 风景名胜
    "12": "其他",  # 地名/地址
    "13": "其他",  # 虚拟门牌号
    "14": "景点",  # 风景名胜
    "15": "其他",  # 事件活动
    "16": "其他",  # 平台数据
    "17": "其他",  # 行政区划
    "18": "其他",  # 兴趣点(POI)
    "19": "其他",  # 通行设施
    "20": "景点",  # 风景名胜
    "22": "其他",  # 室内设施
    "97": "其他",  # 高德内部
    "99": "其他",  # 高德内部
}


# Categories we expose in the frontend. The explore-around sync sends
# these as `keywords`; we accept the matched keyword as the POI's
# primary category so the filter chip behaviour matches user intent
# better than the AMap typecode (which can classify e.g. a "大众点评
# 美食推荐" POI as "购物" via its 06xxxx typecode).
_KNOWN_CATEGORIES = {"餐饮", "购物", "景点", "休闲", "住宿", "服务", "其他"}


def _category_for(typecode: str) -> str:
    if not typecode or len(typecode) < 2:
        return "其他"
    return _TYPE_TO_CATEGORY.get(typecode[:2], "其他")


class GaodeAroundFetcher(Fetcher):
    """`type_name = "gaode-around"` fetcher.

    config schema:
      - keywords: list[str]      (default ["餐饮", "购物", "景点", "休闲"])
      - center_lat: float        (default 39.908823 — Beijing Tiananmen)
      - center_lng: float        (default 116.397470)
      - radius_km: int           (default 3, max 50)
      - page_size: int           (default 20, max 25 per Gaode limit)
      - region: str | None       (optional city/adcode, e.g. "北京")
    """

    type_name = "gaode-around"

    async def fetch(self, config: dict[str, Any]) -> list[ArticleItem]:
        key = config.get("key") or settings.amap_rest_key
        if not key:
            raise ValueError(
                "GaodeAroundFetcher requires `key` in config or AMAP_REST_KEY env"
            )

        keywords: list[str] = config.get("keywords") or list(_KNOWN_CATEGORIES - {"其他"})
        center_lat: float = float(config.get("center_lat", 39.908823))
        center_lng: float = float(config.get("center_lng", 116.397470))
        radius_km: int = int(config.get("radius_km", 3))
        radius_m = max(100, min(radius_km * 1000, 50_000))
        page_size: int = max(1, min(int(config.get("page_size", 20)), 25))
        region: str | None = config.get("region")

        items: list[ArticleItem] = []
        import asyncio
        async with httpx.AsyncClient(timeout=20) as client:
            for kw_idx, kw in enumerate(keywords[:8]):
                params: dict[str, Any] = {
                    "key": key,
                    "keywords": kw,
                    "location": f"{center_lng},{center_lat}",
                    "radius": radius_m,
                    "offset": page_size,
                    "page": 1,
                    "extensions": "base",
                    "output": "json",
                }
                if region:
                    params["region"] = region

                # AMap place/text is rate-limited (CUQPS_HAS_EXCEEDED_THE_LIMIT)
                # for sequential calls. Retry with backoff and pace keyword
                # requests so a 6-keyword sync doesn't trip the per-second
                # QPS limit.
                data: dict[str, Any] = {}
                for attempt in range(3):
                    try:
                        resp = await client.get(
                            "https://restapi.amap.com/v3/place/text", params=params
                        )
                        resp.raise_for_status()
                    except httpx.HTTPError as e:
                        logger.warning("Gaode around fetch failed for kw=%s: %s", kw, e)
                        data = {}
                        break

                    data = resp.json()
                    if str(data.get("status")) == "1":
                        break
                    if str(data.get("status")) == "0" and "LIMIT" in str(data.get("info", "")).upper():
                        wait = 1.0 * (attempt + 1)
                        logger.warning(
                            "Gaode rate-limited for kw=%s (attempt %d), retrying in %.1fs",
                            kw, attempt + 1, wait,
                        )
                        await asyncio.sleep(wait)
                        continue
                    logger.warning("Gaode non-OK status for kw=%s: %s", kw, data.get("info"))
                    break
                else:
                    logger.warning("Gaode rate-limit retries exhausted for kw=%s", kw)

                # Pace subsequent keyword requests.
                if kw_idx < len(keywords) - 1:
                    await asyncio.sleep(0.35)
                for p in data.get("pois") or []:
                    try:
                        loc = (p.get("location") or "").split(",")
                        if len(loc) != 2:
                            continue
                        lng, lat = float(loc[0]), float(loc[1])
                    except (ValueError, TypeError):
                        continue

                    name = (p.get("name") or "").strip()
                    if not name:
                        continue

                    typecode = p.get("typecode") or ""
                    # Use the keyword that was searched (more accurate than
                    # the AMap typecode, which can be over-specific) and fall
                    # back to the typecode→category table.
                    category = kw if kw in _KNOWN_CATEGORIES else _category_for(typecode)

                    items.append(
                        ArticleItem(
                            title=name,
                            url=p.get("detail_url") or "",
                            cover=None,
                            summary=(p.get("address") or "")[:200] or None,
                            heat=0,
                            rank=0,
                            author=p.get("pname") or None,
                            extra={
                                "lat": lat,
                                "lng": lng,
                                "category": category,
                                "address": p.get("address") or "",
                                "typecode": typecode,
                                "tel": p.get("tel") or "",
                                "source_id": p.get("id") or "",
                                "source_label": "高德地图",
                                "keyword": kw,
                            },
                        )
                    )

        logger.info("GaodeAroundFetcher returned %d items", len(items))
        return items
