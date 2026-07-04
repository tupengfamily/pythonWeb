"""Todo API — CRUD + status toggle for the personal todo list."""

from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from app.core.db import DbSession
from app.core.deps import CurrentUser
from app.schemas.todo import TodoCreate, TodoList, TodoResponse, TodoUpdate
from app.services import todo_service

router = APIRouter()


@router.get("", response_model=TodoList)
async def list_todos(
    user: CurrentUser,
    db: DbSession,
    status: Optional[str] = Query(None, max_length=16),
    category: Optional[str] = Query(None, max_length=64),
    search: Optional[str] = Query(None, max_length=128),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
):
    rows, total = await todo_service.list_todos(
        db,
        status=status,
        category=category,
        search=search,
        page=page,
        page_size=page_size,
    )
    return TodoList(
        items=[TodoResponse(**todo_service._to_dict(t)) for t in rows],
        total=total,
        page=page,
        page_size=page_size,
        has_more=page * page_size < total,
    )


@router.post("", response_model=TodoResponse, status_code=201)
async def create_todo(
    body: TodoCreate, user: CurrentUser, db: DbSession
):
    t = await todo_service.create_todo(db, body)
    return TodoResponse(**todo_service._to_dict(t))


@router.get("/todos/{todo_id}", response_model=TodoResponse)
async def get_todo(todo_id: int, user: CurrentUser, db: DbSession):
    t = await todo_service.get_todo(db, todo_id)
    if t is None:
        raise HTTPException(404, f"todo {todo_id} not found")
    return TodoResponse(**todo_service._to_dict(t))


@router.patch("/todos/{todo_id}", response_model=TodoResponse)
async def update_todo(
    todo_id: int, body: TodoUpdate, user: CurrentUser, db: DbSession
):
    t = await todo_service.update_todo(db, todo_id, body)
    if t is None:
        raise HTTPException(404, f"todo {todo_id} not found")
    return TodoResponse(**todo_service._to_dict(t))


@router.delete("/todos/{todo_id}", status_code=204)
async def delete_todo(todo_id: int, user: CurrentUser, db: DbSession):
    ok = await todo_service.delete_todo(db, todo_id)
    if not ok:
        raise HTTPException(404, f"todo {todo_id} not found")
    return None


@router.post("/todos/{todo_id}/toggle", response_model=TodoResponse)
async def toggle_done(todo_id: int, user: CurrentUser, db: DbSession):
    t = await todo_service.toggle_done(db, todo_id)
    if t is None:
        raise HTTPException(404, f"todo {todo_id} not found")
    return TodoResponse(**todo_service._to_dict(t))
