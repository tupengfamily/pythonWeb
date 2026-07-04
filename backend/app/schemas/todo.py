"""Pydantic schemas for the todos capability."""

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator

from app.models.todo import (
    CONTENT_TYPES,
    PRIORITIES,
    STATUSES,
    PRIORITY_HIGH,
    PRIORITY_LOW,
    PRIORITY_NORMAL,
    STATUS_DONE,
    STATUS_PENDING,
    TYPE_CODE,
    TYPE_MARKDOWN,
    TYPE_PLAIN,
    TYPE_RICH,
)


class TodoCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    content_type: str = TYPE_PLAIN
    body: str | None = None
    body_json: dict[str, Any] | None = None
    status: str = STATUS_PENDING
    priority: str = PRIORITY_NORMAL
    category: str = "默认"
    tags: list[str] = Field(default_factory=list)
    code_language: str | None = Field(default=None, max_length=32)
    due_at: str | None = Field(default=None, max_length=32)
    sort_order: int = 0

    @field_validator("content_type")
    @classmethod
    def _check_type(cls, v: str) -> str:
        if v not in CONTENT_TYPES:
            raise ValueError(f"content_type must be one of {CONTENT_TYPES}")
        return v

    @field_validator("status")
    @classmethod
    def _check_status(cls, v: str) -> str:
        if v not in STATUSES:
            raise ValueError(f"status must be one of {STATUSES}")
        return v

    @field_validator("priority")
    @classmethod
    def _check_priority(cls, v: str) -> str:
        if v not in PRIORITIES:
            raise ValueError(f"priority must be one of {PRIORITIES}")
        return v


class TodoUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    content_type: str | None = None
    body: str | None = None
    body_json: dict[str, Any] | None = None
    status: str | None = None
    priority: str | None = None
    category: str | None = Field(default=None, max_length=64)
    tags: list[str] | None = None
    code_language: str | None = Field(default=None, max_length=32)
    due_at: str | None = Field(default=None, max_length=32)
    sort_order: int | None = None

    @field_validator("content_type")
    @classmethod
    def _check_type(cls, v: str | None) -> str | None:
        if v is None:
            return v
        if v not in CONTENT_TYPES:
            raise ValueError(f"content_type must be one of {CONTENT_TYPES}")
        return v

    @field_validator("status")
    @classmethod
    def _check_status(cls, v: str | None) -> str | None:
        if v is None and v is not None:  # noqa
            return v
        if v is not None and v not in STATUSES:
            raise ValueError(f"status must be one of {STATUSES}")
        return v

    @field_validator("priority")
    @classmethod
    def _check_priority(cls, v: str | None) -> str | None:
        if v is not None and v not in PRIORITIES:
            raise ValueError(f"priority must be one of {PRIORITIES}")
        return v


class TodoResponse(BaseModel):
    id: int
    title: str
    content_type: str
    body: str | None
    body_html: str | None
    body_json: dict[str, Any] | None
    status: str
    priority: str
    category: str
    tags: list[str]
    code_language: str | None
    due_at: str | None
    sort_order: int
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None


class TodoList(BaseModel):
    items: list[TodoResponse]
    total: int
    page: int
    page_size: int
    has_more: bool
