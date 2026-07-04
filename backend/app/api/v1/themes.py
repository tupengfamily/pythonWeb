"""Themes API: list preset themes."""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter()


class ThemeInfo(BaseModel):
    id: str
    name: str
    description: str


THEMES: list[ThemeInfo] = [
    ThemeInfo(id="light", name="浅色现代仪表盘", description="白底 + 蓝色主色 + 圆角,适合日间使用"),
    ThemeInfo(id="dark", name="暗色现代仪表盘", description="深灰底 + 高饱和强调色,适合夜间使用"),
    ThemeInfo(id="light-min", name="浅色极简留白", description="白底 + 弱装饰 + 大留白,适合阅读"),
    ThemeInfo(id="dark-min", name="暗色极简留白", description="深灰底 + 极弱对比,适合夜间阅读"),
    ThemeInfo(id="blue-pro", name="蓝调专业版", description="浅蓝底 + 深蓝主色 + 紧凑布局,适合高密度信息"),
]


@router.get("", response_model=list[ThemeInfo])
async def list_themes() -> list[ThemeInfo]:
    """Return all preset themes."""
    return THEMES