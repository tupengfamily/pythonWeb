"""Pydantic schemas for the explore-around capability."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


CategoryType = Literal["餐饮", "购物", "景点", "休闲", "住宿", "服务", "其他"]


class POICreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    category: str = Field(default="其他", max_length=64)
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    address: str | None = Field(default=None, max_length=512)
    source_id: str | None = Field(default=None, max_length=64)
    source_url: str | None = Field(default=None, max_length=2048)
    tags: list[str] = Field(default_factory=list)
    extra: dict[str, Any] = Field(default_factory=dict)


class POIUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    category: str | None = Field(default=None, max_length=64)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
    address: str | None = Field(default=None, max_length=512)
    source_id: str | None = Field(default=None, max_length=64)
    source_url: str | None = Field(default=None, max_length=2048)
    tags: list[str] | None = None
    extra: dict[str, Any] | None = None


class POIResponse(BaseModel):
    id: int
    name: str
    category: str
    lat: float
    lng: float
    address: str | None
    source_id: str | None
    source_url: str | None
    tags: list[str]
    extra: dict[str, Any]
    distance_km: float | None = None
    map_url: str | None = None
    created_at: datetime
    updated_at: datetime


class POIList(BaseModel):
    items: list[POIResponse]
    total: int
    page: int
    page_size: int
    has_more: bool


class SyncFromGaodeRequest(BaseModel):
    """Body for POST /explore/pois/sync-from-gaode — fetches a page of
    places near a coordinate from the Gaode REST API and persists them."""

    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    radius_km: float = Field(default=3.0, gt=0, le=50)
    keywords: list[str] = Field(
        default_factory=lambda: ["餐饮", "购物", "景点", "休闲"],
        description="Gaode place-search keywords; one request per keyword.",
    )
    page_size: int = Field(default=20, ge=1, le=25)
    category: str = Field(default="其他", max_length=64)

    @field_validator("keywords")
    @classmethod
    def cap_keywords(cls, v: list[str]) -> list[str]:
        # Cap to a small batch — Gaode costs a request per keyword.
        return v[:8]
