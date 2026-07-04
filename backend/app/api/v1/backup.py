"""Backup API: export / import / preview."""

import json
from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.db import DbSession
from app.core.deps import CurrentUser
from app.services import backup as backup_service

router = APIRouter()
settings = get_settings()


class ImportResponse(BaseModel):
    counters: dict[str, dict[str, int]]


@router.get("/export")
async def export_backup(user: CurrentUser, db: DbSession):
    """Download all data as JSON."""
    data = await backup_service.export_data(db)
    body = json.dumps(data, ensure_ascii=False, indent=2)
    ts = datetime.utcnow().strftime("%Y%m%d-%H%M%S")
    filename = f"personal-hub-backup-{ts}.json"
    return JSONResponse(
        content=data,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
        },
    )


class ImportRequest(BaseModel):
    data: dict[str, Any]
    include: list[str] | None = None


@router.post("/preview")
async def preview(body: ImportRequest, user: CurrentUser, db: DbSession):
    return await backup_service.preview_import(db, body.data)


@router.post("/import", response_model=ImportResponse)
async def import_backup(body: ImportRequest, user: CurrentUser, db: DbSession):
    try:
        counters = await backup_service.import_data(db, body.data)
    except ValueError as e:
        raise HTTPException(422, str(e))
    return ImportResponse(counters=counters)