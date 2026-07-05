"""Pydantic schema for plugin.yaml."""

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

LayoutType = Literal[
    "card-grid", "list", "cover-list", "nav-wall", "map-list",
    # hot-news-spotlight: hero + top-3 + grid layout used by hot-news.
    "spotlight-wall",
]


class ColumnSpec(BaseModel):
    key: str
    label: str | None = None
    width: str | None = None
    formatter: (
        Literal["number-format", "date-format", "truncate", "distance-format", "coord-format"]
        | None
    ) = None
    link_to_url: bool | None = None


class RefreshSpec(BaseModel):
    manual: bool = True
    auto: dict[str, Any] = Field(default_factory=dict)


class SourceSpec(BaseModel):
    key: str
    name: str
    type: Literal["rss", "html", "api", "custom", "gaode-around"]
    enabled: bool = False
    refresh_interval_seconds: int = 0
    config: dict[str, Any] = Field(default_factory=dict)


class PluginSpec(BaseModel):
    id: str
    name: str
    icon: str = "📦"
    description: str | None = None
    layout: LayoutType
    columns: list[ColumnSpec] = Field(default_factory=list)
    refresh: RefreshSpec = Field(default_factory=RefreshSpec)
    sources: list[SourceSpec] = Field(default_factory=list)
    version: str = "1.0.0"
    sort_order: int = 0

    @field_validator("id")
    @classmethod
    def validate_id(cls, v: str) -> str:
        if not v.replace("-", "").replace("_", "").isalnum():
            raise ValueError("plugin id must be kebab/snake case alnum")
        return v