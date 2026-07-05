"""Plugin loader — scans plugins/<id>/plugin.yaml on startup, UPSERTs to DB."""

import logging
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy import select

from app.models.plugin import Plugin
from app.models.source import Source
from app.schemas.plugin import PluginSpec

logger = logging.getLogger(__name__)


# Built-in plugin templates — these are seeded on first startup into plugins/
# if no plugin.yaml is found on disk.
BUILTIN_PLUGINS: dict[str, dict[str, Any]] = {
    "hot-news": {
        "id": "hot-news",
        "name": "热点新闻",
        "icon": "📰",
        "description": "实时聚合各大平台热门新闻(百度/微博/36kr/虎嗅/微信),突出热点展示 + 摘要预览",
        "layout": "spotlight-wall",
        "columns": [
            {"key": "rank", "label": "排名", "width": "10%"},
            {"key": "title", "label": "标题", "width": "55%", "link_to_url": True},
            {"key": "heat", "label": "热度", "formatter": "number-format"},
            {"key": "source_label", "label": "来源"},
        ],
        "refresh": {"manual": True, "auto": {"enabled": True, "interval": 3600}},
        "version": "1.1.0",
        "sort_order": 1,
        "sources": [
            {
                "key": "baidu-hot",
                "name": "百度热搜",
                "type": "html",
                "enabled": True,
                "refresh_interval_seconds": 3600,
                "config": {
                    "url": "https://top.baidu.com/board?tab=realtime",
                    "item_selector": "div[class^=\"content_\"]",
                    "fields": {
                        "title": "div.c-single-text-ellipsis::text",
                        "url": "a[class^=\"title_\"]::attr(href)"
                    },
                    # 百度热搜列表页每条带一段描述文字,这里抓来当摘要
                    "summary_selector": "div[class^=\"desc_\"]::text"
                },
            },
            {
                "key": "weibo-hot",
                "name": "微博热搜",
                "type": "html",
                "enabled": True,
                "refresh_interval_seconds": 3600,
                "config": {
                    "url": "https://s.weibo.com/top/summary",
                    "headers": {
                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                        "Referer": "https://s.weibo.com/",
                    },
                    "item_selector": "td-02 a",
                    "fields": {
                        "title": "::text",
                        "url": "::attr(href)"
                    }
                    # 微博热搜列表页没有摘要文本,留空,UI 显示"暂无摘要"
                },
            },
            {
                "key": "36kr-hot",
                "name": "36氪热榜",
                "type": "html",
                "enabled": True,
                "refresh_interval_seconds": 3600,
                "config": {
                    "url": "https://www.36kr.com/hot-list/catalog",
                    "headers": {
                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                    },
                    "item_selector": "a.article-item-title, .hot-list-item a",
                    "fields": {
                        "title": "::text",
                        "url": "::attr(href)"
                    },
                    # 36kr 卡片常带简介;若 selector 未命中,保持 null 不阻塞
                    "summary_selector": ".article-item-description, .hot-list-item-desc"
                },
            },
            {
                "key": "huxiu-hot",
                "name": "虎嗅热文",
                "type": "html",
                "enabled": True,
                "refresh_interval_seconds": 3600,
                "config": {
                    "url": "https://www.huxiu.com/",
                    "headers": {
                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                    },
                    "item_selector": "a.mod-b-left, a.title, .article-item h2 a",
                    "fields": {
                        "title": "::text",
                        "url": "::attr(href)"
                    }
                    # 虎嗅首页卡片有时带摘要;未命中也不影响主流程
                },
            },
        ],
    },
    "music": {
        "id": "music",
        "name": "音乐榜单",
        "icon": "🎵",
        "description": "聚合各大音乐平台榜单(网易云/QQ音乐)",
        "layout": "list",
        "columns": [
            {"key": "rank", "label": "排名", "width": "8%"},
            {"key": "title", "label": "歌曲", "width": "40%", "link_to_url": True},
            {"key": "author", "label": "艺术家", "width": "25%"},
            {"key": "heat", "label": "热度", "formatter": "number-format", "width": "15%"},
            {"key": "source_label", "label": "来源", "width": "12%"},
        ],
        "refresh": {"manual": True, "auto": {"enabled": True, "interval": 7200}},
        "version": "1.0.0",
        "sort_order": 2,
        "sources": [
            {
                "key": "netease-toplist",
                "name": "网易云热歌榜",
                "type": "html",
                "enabled": True,
                "refresh_interval_seconds": 7200,
                "config": {
                    "url": "https://music.163.com/discover/toplist?id=3778678",
                    "headers": {
                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                        "Referer": "https://music.163.com/",
                    },
                    # 网易云把 200 首歌的完整数据 server-side 注入到
                    # <textarea id="song-list-pre-data"> 的 innerText 里(JSON)。
                    # 这比 select DOM 节点可靠(页面大量 Vue 模板未编译)。
                    "item_selector": "textarea#song-list-pre-data",
                    "fields": {
                        "title": "__json.name",
                        "url": "__json.id",
                        "author": "__json.artists[0].name"
                    },
                    # 拼出歌曲详情页(用 id 走 /song?id=XX 即可)
                    "url_template": "https://music.163.com/song?id={id}"
                },
            },
        ],
    },
    "novel": {
        "id": "novel",
        "name": "小说榜单",
        "icon": "📚",
        "description": "聚合小说站榜单(起点月票榜)",
        "layout": "cover-list",
        "columns": [
            {"key": "rank", "label": "排名", "width": "8%"},
            {"key": "title", "label": "书名", "width": "35%", "link_to_url": True},
            {"key": "author", "label": "作者", "width": "20%"},
            {"key": "summary", "label": "简介", "formatter": "truncate"},
        ],
        "refresh": {"manual": True, "auto": {"enabled": True, "interval": 7200}},
        "version": "1.0.0",
        "sort_order": 3,
        "sources": [
            {
                "key": "douban-top250",
                "name": "豆瓣读书 Top 250",
                "type": "html",
                "enabled": True,
                "refresh_interval_seconds": 86400,
                "config": {
                    "url": "https://book.douban.com/top250",
                    "headers": {
                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                    },
                    # 豆瓣 top250 一次只列 25 本,需要分页(start=0/25/50/...)
                    # 简单做法:用 max_pages 跑 10 页 = 250 本
                    "item_selector": "div.pl2",
                    "fields": {
                        "title": "a::text",
                        "url": "a::attr(href)",
                        "author": "p.pl::text",
                        "summary": "p.quote span::text"
                    },
                    "source_label": "豆瓣读书",
                    "max_items": 250,
                    "pagination": {
                        "param": "start",
                        "step": 25,
                        "max_pages": 10
                    }
                },
            },
        ],
    },
    "explore-around": {
        "id": "explore-around",
        "name": "周边",
        "icon": "📍",
        "description": "获取当前位置并显示周边吃喝玩乐(高德地图)",
        "layout": "map-list",
        "columns": [
            {"key": "name", "label": "名称", "width": "30%"},
            {"key": "category", "label": "类别", "width": "12%"},
            {"key": "summary", "label": "地址", "formatter": "truncate", "width": "30%"},
            {"key": "distance_format", "label": "距离", "formatter": "distance-format", "width": "13%"},
            {"key": "map_link", "label": "导航", "width": "15%"},
        ],
        "refresh": {"manual": True, "auto": {"enabled": False, "interval": 0}},
        "version": "1.0.0",
        "sort_order": 4,
        "sources": [
            {
                "key": "gaode-around-default",
                "name": "高德地图周边(默认)",
                "type": "gaode-around",
                "enabled": True,
                "refresh_interval_seconds": 0,
                "config": {
                    "keywords": ["餐饮", "购物", "景点", "休闲", "住宿", "服务"],
                    "radius_km": 3,
                    "page_size": 20
                },
            },
        ],
    },
}


def seed_builtin_plugin_files(plugins_dir: Path) -> None:
    """If a built-in plugin.yaml doesn't exist on disk, write it.

    Tolerates a read-only mount (e.g. docker-compose `:ro` bind-mount of the
    plugins directory): in that case the in-process BUILTIN_PLUGINS dict still
    drives seeding into the DB via load_plugins_from_disk. Disk files are
    best-effort and only matter for offline editing by the operator.
    """
    try:
        plugins_dir.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        logger.warning("Cannot create plugins dir %s (%s); skipping disk seed.",
                       plugins_dir, e)
        return

    for pid, data in BUILTIN_PLUGINS.items():
        plugin_dir = plugins_dir / pid
        try:
            plugin_dir.mkdir(exist_ok=True)
        except OSError as e:
            logger.warning("Cannot mkdir %s (%s); skipping disk seed for %s.",
                           plugin_dir, e, pid)
            continue
        yaml_path = plugin_dir / "plugin.yaml"
        if yaml_path.exists():
            continue
        try:
            yaml_path.write_text(
                yaml.safe_dump(data, allow_unicode=True, sort_keys=False),
                encoding="utf-8",
            )
            logger.info("Seeded built-in plugin YAML: %s", yaml_path)
        except OSError as e:
            # Read-only filesystem or permission denied — fall back silently.
            logger.warning(
                "Cannot write %s (%s); relying on in-memory BUILTIN_PLUGINS.",
                yaml_path, e,
            )


async def load_plugins_from_disk(plugins_dir: Path, db) -> None:
    """Scan plugins_dir for plugin.yaml, UPSERT to plugins table, and
    seed Source records (disabled by default unless plugin YAML says enabled).

    Falls back to in-memory BUILTIN_PLUGINS when no plugin.yaml is on disk
    (e.g. when the directory is mounted read-only)."""
    seed_builtin_plugin_files(plugins_dir)

    yaml_files = sorted(plugins_dir.glob("*/plugin.yaml"))
    if not yaml_files:
        logger.warning(
            "No plugin.yaml files found under %s; falling back to "
            "in-memory BUILTIN_PLUGINS.", plugins_dir,
        )
        for pid, data in BUILTIN_PLUGINS.items():
            try:
                spec = PluginSpec(**data)
                yaml_text = yaml.safe_dump(data, allow_unicode=True, sort_keys=False)
                await _upsert_plugin(db, spec, yaml_text=yaml_text)
                await _seed_sources(db, spec)
            except Exception as e:
                logger.exception("Failed to load builtin plugin %s: %s", pid, e)
        return

    for yaml_path in yaml_files:
        try:
            text = yaml_path.read_text(encoding="utf-8")
            raw = yaml.safe_load(text) or {}
            spec = PluginSpec(**raw)
        except Exception as e:
            logger.exception("Failed to parse %s: %s", yaml_path, e)
            continue

        await _upsert_plugin(db, spec, yaml_text=text)
        await _seed_sources(db, spec)


async def _upsert_plugin(db, spec: PluginSpec, yaml_text: str) -> None:
    result = await db.execute(select(Plugin).where(Plugin.id == spec.id))
    existing = result.scalar_one_or_none()
    if existing is None:
        db.add(
            Plugin(
                id=spec.id,
                name=spec.name,
                icon=spec.icon,
                description=spec.description,
                layout=spec.layout,
                columns=[c.model_dump(exclude_none=True) for c in spec.columns],
                refresh=spec.refresh.model_dump(),
                enabled=True,
                sort_order=spec.sort_order,
                version=spec.version,
                source_yaml=yaml_text,
            )
        )
    else:
        existing.name = spec.name
        existing.icon = spec.icon
        existing.description = spec.description
        existing.layout = spec.layout
        existing.columns = [c.model_dump(exclude_none=True) for c in spec.columns]
        existing.refresh = spec.refresh.model_dump()
        existing.sort_order = spec.sort_order
        existing.version = spec.version
        existing.source_yaml = yaml_text
        # Auto-enable the plugin if it gained its first source from a
        # previously-empty list. This catches the case where a BUILTIN
        # plugin (like `novel`) was loaded with no sources on a previous
        # boot — and the operator hasn't explicitly disabled it. We do
        # NOT touch the flag if the operator previously set it to 0.
        if not existing.enabled and len(spec.sources) > 0 and any(s.enabled for s in spec.sources):
            existing.enabled = True
            logger.info("Auto-enabled plugin %s (now has enabled sources).", spec.id)
    await db.commit()
    logger.info("Upserted plugin: %s", spec.id)


async def _seed_sources(db, spec: PluginSpec) -> None:
    """Insert Source rows for each entry in plugin.yaml's sources list.
    Existing sources (matched by plugin_id+key) are NOT modified here — that
    is the operator's responsibility via the API."""
    for src in spec.sources:
        result = await db.execute(
            select(Source).where(
                Source.plugin_id == spec.id, Source.key == src.key
            )
        )
        existing = result.scalar_one_or_none()
        if existing is None:
            db.add(
                Source(
                    plugin_id=spec.id,
                    key=src.key,
                    name=src.name,
                    type=src.type,
                    config=src.config,
                    enabled=src.enabled,
                    refresh_interval_seconds=src.refresh_interval_seconds,
                )
            )
    await db.commit()