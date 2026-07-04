"""FetchTask API: query task status."""

from datetime import datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from app.core.db import DbSession
from app.core.deps import CurrentUser
from app.models.fetch_task import FetchTask

router = APIRouter()


class FetchTaskResponse(BaseModel):
    id: int
    source_id: int
    status: str
    started_at: datetime | None
    finished_at: datetime | None
    success_count: int
    inserted_count: int
    updated_count: int
    error_message: str | None


@router.get("/{task_id}", response_model=FetchTaskResponse)
async def get_task(task_id: int, user: CurrentUser, db: DbSession):
    t = (
        await db.execute(select(FetchTask).where(FetchTask.id == task_id))
    ).scalar_one_or_none()
    if t is None:
        raise HTTPException(404, "Task not found")
    return FetchTaskResponse(
        id=t.id,
        source_id=t.source_id,
        status=t.status,
        started_at=t.started_at,
        finished_at=t.finished_at,
        success_count=t.success_count,
        inserted_count=t.inserted_count,
        updated_count=t.updated_count,
        error_message=t.error_message,
    )