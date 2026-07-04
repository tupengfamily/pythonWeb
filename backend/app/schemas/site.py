"""Site Pydantic schemas."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, HttpUrl, field_validator


class SiteCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    url: str = Field(min_length=1, max_length=2048)
    icon: str | None = Field(default=None, max_length=512)
    description: str | None = None
    category: str = Field(default="默认", max_length=64)
    sort_order: int = 0
    is_favorited: bool = False
    embed_mode: Literal["new_tab", "iframe"] = "new_tab"

    @field_validator("url")
    @classmethod
    def validate_url(cls, v: str) -> str:
        v = v.strip()
        if not (v.startswith("http://") or v.startswith("https://")):
            raise ValueError("URL must start with http:// or https://")
        return v


class SiteUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=64)
    url: str | None = Field(default=None, min_length=1, max_length=2048)
    icon: str | None = Field(default=None, max_length=512)
    description: str | None = None
    category: str | None = Field(default=None, max_length=64)
    sort_order: int | None = None
    is_favorited: bool | None = None
    embed_mode: Literal["new_tab", "iframe"] | None = None


class SiteResponse(BaseModel):
    id: int
    name: str
    url: str
    icon: str | None
    description: str | None
    category: str
    sort_order: int
    is_favorited: bool
    embed_mode: str
    created_at: datetime
    updated_at: datetime


class SiteReorderItem(BaseModel):
    id: int
    sort_order: int


class SiteReorderRequest(BaseModel):
    items: list[SiteReorderItem]


class CategoryGroup(BaseModel):
    category: str
    sites: list[SiteResponse]