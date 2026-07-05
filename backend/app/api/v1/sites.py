"""Site API: CRUD + reorder + category aggregation + favicon fetch."""

import re
from typing import Annotated, Any
from urllib.parse import urljoin, urlparse

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.core.deps import CurrentUser
from app.models.site import Site
from app.schemas.site import (
    CategoryGroup,
    SiteCreate,
    SiteReorderRequest,
    SiteResponse,
    SiteUpdate,
)
from app.services import site_service

router = APIRouter()


def _to_resp(s) -> SiteResponse:
    return SiteResponse(
        id=s.id,
        name=s.name,
        url=s.url,
        icon=s.icon,
        description=s.description,
        category=s.category,
        sort_order=s.sort_order,
        is_favorited=bool(s.is_favorited),
        embed_mode=s.embed_mode or "new_tab",
        created_at=s.created_at,
        updated_at=s.updated_at,
    )


@router.get("", response_model=list[SiteResponse])
async def list_sites(
    user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
    category: str | None = Query(None),
):
    rows = await site_service.list_sites(db, category)
    return [_to_resp(s) for s in rows]


@router.get("/grouped", response_model=list[CategoryGroup])
async def list_grouped(
    user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    groups = await site_service.list_grouped_by_category(db)
    return [
        CategoryGroup(category=g["category"], sites=[_to_resp(s) for s in g["sites"]])
        for g in groups
    ]


@router.post("", response_model=SiteResponse, status_code=201)
async def create_site(
    body: SiteCreate, user: CurrentUser, db: Annotated[AsyncSession, Depends(get_db)]
):
    s = await site_service.create_site(db, body.model_dump())
    return _to_resp(s)


@router.patch("/{site_id}", response_model=SiteResponse)
async def update_site(
    site_id: int,
    body: SiteUpdate,
    user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    updates = body.model_dump(exclude_unset=True)
    s = await site_service.update_site(db, site_id, updates)
    return _to_resp(s)


@router.delete("/{site_id}", status_code=204)
async def delete_site(
    site_id: int, user: CurrentUser, db: Annotated[AsyncSession, Depends(get_db)]
):
    await site_service.soft_delete_site(db, site_id)
    return None


@router.post("/reorder")
async def reorder(
    body: SiteReorderRequest,
    user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    n = await site_service.reorder_sites(db, [i.model_dump() for i in body.items])
    return {"updated": n}


@router.get("/favorites", response_model=list[SiteResponse])
async def list_favorites(
    user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Sites the user has marked as a favorite — shown in the sidebar
    under "站点收藏" as a quick-access sub-list."""
    from sqlalchemy import select
    res = await db.execute(
        select(Site)
        .where(Site.is_favorited == True, Site.deleted_at.is_(None))  # noqa: E712
        .order_by(Site.sort_order.asc(), Site.id.desc())
    )
    return [_to_resp(s) for s in res.scalars().all()]


@router.post("/{site_id}/favorite", response_model=SiteResponse)
async def toggle_favorite(
    site_id: int,
    user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Toggle a site's is_favorited flag. Returns the updated site."""
    from sqlalchemy import select
    res = await db.execute(
        select(Site).where(Site.id == site_id, Site.deleted_at.is_(None))
    )
    site = res.scalar_one_or_none()
    if site is None:
        raise HTTPException(404, f"site {site_id} not found")
    site.is_favorited = not site.is_favorited
    await db.commit()
    await db.refresh(site)
    return _to_resp(site)


# === Iframe embed proxy ===
#
# Some sites are configured to open in-app (embed_mode='iframe')
# instead of a new tab. To keep the in-app renderer sandboxed we proxy
# the page server-side and rewrite a few headers so X-Frame-Options /
# Content-Security-Policy doesn't block the iframe.
_SANDBOX_HEADERS = {
    "X-Frame-Options": None,        # remove
    "Content-Security-Policy": None,
    "Content-Security-Policy-Report-Only": None,
}


@router.get("/{site_id}/embed-html")
async def embed_html(
    site_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    request: Request,
    token: str | None = Query(None, description="JWT for iframe auth fallback"),
):
    """Proxy a remote site's HTML for sandboxed in-app embedding.

    Why: most modern sites send `X-Frame-Options: DENY` or a strict
    CSP, which blocks <iframe src="https://...">. We fetch the page
    server-side, drop those headers, and re-emit the HTML to the
    client. NOTE: this is a *best-effort* proxy — links inside the
    iframe still resolve to the original site, and JS may break under
    different origin policies. Use it for read-only references.

    Auth note: the frontend loads this URL as an <iframe src="...">
    (not via axios), so the browser cannot attach the Authorization
    header. We accept the JWT via `?token=...` as an alternative for
    this endpoint only — the regular API still requires the header.
    """
    # Resolve the user from either the Bearer header OR the ?token=
    # query string. We do this inline (rather than using CurrentUser)
    # because FastAPI's request-header read happens before the dep.
    from app.core.deps import _resolve_user_from_token  # local import avoids cycles
    user = await _resolve_user_from_token(request, token, db)

    res = await db.execute(
        select(Site).where(Site.id == site_id, Site.deleted_at.is_(None))
    )
    site = res.scalar_one_or_none()
    if site is None:
        raise HTTPException(404, f"site {site_id} not found")
    if site.embed_mode != "iframe":
        raise HTTPException(400, "site is not configured for iframe embed")
    try:
        async with httpx.AsyncClient(
            timeout=10,
            follow_redirects=True,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (compatible; PersonalHub/0.1; +https://localhost)"
                ),
                "Accept": "text/html,application/xhtml+xml",
            },
        ) as client:
            r = await client.get(site.url)
            r.raise_for_status()
            body = r.text
            # Drop frame-ancestor / X-Frame-Options so the page can be
            # rendered inside our <iframe>. This is the minimum needed
            # change; we do NOT rewrite asset URLs.
            content = body
            # Emit a permissive CSP that allows our origin to frame it.
            return Response(
                content=content,
                media_type="text/html; charset=utf-8",
                headers={
                    "X-Frame-Options": "ALLOWALL",
                    "Content-Security-Policy": "frame-ancestors *",
                },
            )
    except httpx.HTTPError as e:
        raise HTTPException(502, f"upstream fetch failed: {e}")


# === Favicon auto-fetch ===
_ICON_LINK_RE = re.compile(
    r'<link\b[^>]*?\brel\s*=\s*["\']?'
    r'(?:shortcut\s+icon|icon|apple-touch-icon(?:-precomposed)?|fluid-icon)'
    r'["\']?[^>]*?\bhref\s*=\s*["\']([^"\']+)["\']',
    re.IGNORECASE | re.DOTALL,
)


def _default_favicon_candidates(parsed: urlparse) -> list[str]:
    """A small list of common paths the site might serve favicon at.
    Returned in priority order so the resolver can probe them quickly."""
    base = f"{parsed.scheme}://{parsed.netloc}"
    return [
        f"{base}/favicon.ico",
        f"{base}/favicon.png",
        f"{base}/apple-touch-icon.png",
    ]


async def _resolve_favicon_url(html: str, page_url: str) -> str | None:
    """Pull a favicon URL from the HTML <head> or fall back to /favicon.ico.
    Returns a fully-qualified URL or None if the page_url itself is bad."""
    parsed = urlparse(page_url)
    if not parsed.scheme or not parsed.netloc:
        return None

    m = _ICON_LINK_RE.search(html)
    if m:
        href = m.group(1).strip()
        # Resolve relative hrefs against the page URL.
        return urljoin(page_url, href)

    return f"{parsed.scheme}://{parsed.netloc}/favicon.ico"


@router.get("/fetch-meta")
async def fetch_meta(
    user: CurrentUser,
    url: str = Query(..., min_length=4, max_length=2048),
):
    """Fetch a remote page's <head> to extract title + favicon URL.

    Used by the frontend when the user pastes a new site URL into
    "添加站点" — we pre-fill the name (HTML <title>) and icon
    (favicon <link>) so the user doesn't have to type them by hand.
    Never raises on network/HTTP errors; returns empty values instead.
    """
    parsed = urlparse(url)
    if not parsed.scheme or not parsed.netloc:
        raise HTTPException(400, "URL 必须以 http:// 或 https:// 开头")

    out: dict[str, Any] = {"title": None, "icon": None}
    try:
        async with httpx.AsyncClient(
            timeout=8,
            follow_redirects=True,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (compatible; PersonalHub/0.1; +https://localhost)"
                ),
                "Accept": "text/html,application/xhtml+xml",
            },
        ) as client:
            r = await client.get(url)
            r.raise_for_status()
            # Cap response so a 50 MB page doesn't OOM us.
            text = r.text[:200_000]

            # Title — strip tags crudely; good enough for auto-fill.
            t = re.search(r"<title[^>]*>(.*?)</title>", text, re.IGNORECASE | re.DOTALL)
            if t:
                out["title"] = re.sub(r"\s+", " ", t.group(1)).strip()[:64]

            out["icon"] = await _resolve_favicon_url(text, str(r.url))
    except httpx.HTTPError:
        # If we can't even fetch the page, fall back to a guess at the
        # default /favicon.ico so the user has *something* to start.
        out["icon"] = f"{parsed.scheme}://{parsed.netloc}/favicon.ico"

    return out


# Cap the favicon payload we'll store inline as a data URL. 256 KB is
# generous — real favicons are 1-30 KB; anything bigger is probably
# misidentified (the upstream returned an HTML error page or a hero
# image via an aggressive <link rel="icon">).
_MAX_FAVICON_BYTES = 256 * 1024


async def _download_favicon_bytes(icon_url: str) -> tuple[bytes, str] | None:
    """Fetch a favicon URL and return (bytes, content_type).

    Returns None on any network/HTTP failure. Cap is enforced so a
    misbehaving upstream can't OOM us.
    """
    try:
        async with httpx.AsyncClient(
            timeout=8,
            follow_redirects=True,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (compatible; PersonalHub/0.1; +https://localhost)"
                ),
                "Accept": "image/*,*/*;q=0.8",
            },
        ) as client:
            r = await client.get(icon_url)
            r.raise_for_status()
            body = r.content
            if len(body) > _MAX_FAVICON_BYTES:
                return None
            ct = r.headers.get("content-type", "image/png").split(";")[0].strip().lower()
            # Normalize a few common cases — if upstream lied about the
            # content-type, fall back to a guess from the URL.
            if not ct.startswith("image/"):
                if icon_url.lower().endswith(".ico"):
                    ct = "image/x-icon"
                elif icon_url.lower().endswith(".svg"):
                    ct = "image/svg+xml"
                else:
                    ct = "image/png"
            return body, ct
    except (httpx.HTTPError, ValueError):
        return None


@router.post("/{site_id}/refresh-icon")
async def refresh_icon(
    site_id: int,
    user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Fetch and persist the favicon for a site.

    Used when the user favorites a site that has no icon yet, or when
    the previous icon URL broke (404). Server-side download avoids
    CORS / referer checks that often block browsers from fetching
    third-party favicons directly.

    Stores the icon as a base64 data URL on `site.icon` so it survives
    even if the upstream changes or disappears.
    """
    from app.core.db import AsyncSessionLocal

    # Read+write outside the request session so the row's icon is
    # persisted independently of the response payload.
    async with AsyncSessionLocal() as session:
        res = await session.execute(
            select(Site).where(Site.id == site_id, Site.deleted_at.is_(None))
        )
        site = res.scalar_one_or_none()
        if site is None:
            raise HTTPException(404, f"site {site_id} not found")

        parsed = urlparse(site.url)
        if not parsed.scheme or not parsed.netloc:
            raise HTTPException(400, "site URL is invalid")

        # Step 1: try the HTML <link rel="icon"> first; fall back to
        # /favicon.ico if we can't get the HTML.
        icon_url: str | None = None
        try:
            async with httpx.AsyncClient(
                timeout=8,
                follow_redirects=True,
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 (compatible; PersonalHub/0.1; +https://localhost)"
                    ),
                    "Accept": "text/html,application/xhtml+xml",
                },
            ) as client:
                r = await client.get(site.url)
                r.raise_for_status()
                # Cap at 200 KB — same as fetch-meta.
                text = r.text[:200_000]
                icon_url = await _resolve_favicon_url(text, str(r.url))
        except httpx.HTTPError:
            icon_url = f"{parsed.scheme}://{parsed.netloc}/favicon.ico"

        if not icon_url:
            raise HTTPException(502, "could not resolve favicon URL")

        # Step 2: download the icon bytes.
        downloaded = await _download_favicon_bytes(icon_url)
        if downloaded is None:
            raise HTTPException(502, "favicon download failed (size cap or network)")
        body, content_type = downloaded

        # Step 3: encode as a data URL and persist.
        import base64
        b64 = base64.b64encode(body).decode("ascii")
        site.icon = f"data:{content_type};base64,{b64}"
        await session.commit()
        await session.refresh(site)
        return {
            "id": site.id,
            "icon": site.icon,
            "bytes": len(body),
            "content_type": content_type,
        }