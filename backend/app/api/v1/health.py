"""Health check."""

import logging

from fastapi import APIRouter
from sqlalchemy import text

from app.core.db import AsyncSessionLocal

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("/healthz")
async def healthz() -> dict:
    """Check DB connectivity."""
    try:
        async with AsyncSessionLocal() as session:
            await session.execute(text("SELECT 1"))
        return {"status": "ok", "db": "ok"}
    except Exception as e:
        logger.exception("healthz DB check failed")
        return {"status": "degraded", "db": "unreachable", "error": str(e)}