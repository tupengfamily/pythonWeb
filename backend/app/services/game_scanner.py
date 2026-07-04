"""Game scanner — discover games from frontend/dist/games/*."""

import json
import logging
from pathlib import Path

import yaml
from sqlalchemy import select

from app.core.config import get_settings
from app.models.game import GameMeta

logger = logging.getLogger(__name__)
settings = get_settings()


GAME_MANIFEST_PATH = Path(settings.data_dir) / "games-manifest.json"


async def scan_and_register_games() -> None:
    """Look for game manifests and UPSERT to GameMeta."""
    candidates: list[dict] = []

    # 1. Look in data/games/*/meta.yaml (developer-provided metadata)
    games_dir = Path("data/games")
    if games_dir.exists():
        for meta_path in sorted(games_dir.glob("*/meta.yaml")):
            try:
                meta = yaml.safe_load(meta_path.read_text(encoding="utf-8"))
                if isinstance(meta, dict) and "id" in meta:
                    candidates.append(meta)
            except Exception as e:
                logger.warning("Failed to parse %s: %s", meta_path, e)

    # 2. Manifest file (built into dist)
    if GAME_MANIFEST_PATH.exists():
        try:
            manifest = json.loads(GAME_MANIFEST_PATH.read_text(encoding="utf-8"))
            for entry in manifest.get("games", []):
                candidates.append(entry)
        except Exception as e:
            logger.warning("Failed to read manifest %s: %s", GAME_MANIFEST_PATH, e)

    if not candidates:
        # Seed the built-in 2048
        candidates.append(
            {
                "id": "2048",
                "name": "2048",
                "description": "经典数字合并游戏",
                "icon": "🧩",
                "category": "puzzle",
                "path": "games/2048",
            }
        )

    from app.core.db import AsyncSessionLocal

    async with AsyncSessionLocal() as session:
        for entry in candidates:
            gid = entry["id"]
            result = await session.execute(select(GameMeta).where(GameMeta.id == gid))
            existing = result.scalar_one_or_none()
            if existing is None:
                session.add(
                    GameMeta(
                        id=gid,
                        name=entry.get("name", gid),
                        description=entry.get("description"),
                        icon=entry.get("icon", "🎮"),
                        category=entry.get("category", "other"),
                        path=entry.get("path", f"games/{gid}"),
                        version=entry.get("version", "1.0.0"),
                    )
                )
                logger.info("Registered new game: %s", gid)
            else:
                existing.name = entry.get("name", existing.name)
                existing.description = entry.get("description", existing.description)
                existing.icon = entry.get("icon", existing.icon)
                existing.category = entry.get("category", existing.category)
                existing.path = entry.get("path", existing.path)
        await session.commit()