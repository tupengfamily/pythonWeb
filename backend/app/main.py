"""FastAPI app entry — lifespan manages scheduler + first-init + plugin load."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.services.plugin_loader import load_plugins_from_disk
from app.services.scheduler import scheduler_service

logger = logging.getLogger("personal_hub")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup/shutdown hooks."""
    logger.info("Personal Hub backend starting (version=%s)", settings.app_version)

    # 1. First-time admin initialization (if users table empty)
    from app.services.init_admin import init_admin_if_needed
    await init_admin_if_needed()

    # 2. Load plugins from disk
    plugins_path = Path(settings.plugins_dir)
    if not plugins_path.exists():
        plugins_path.mkdir(parents=True, exist_ok=True)
        logger.warning("Created empty plugins dir at %s", plugins_path)

    async with scheduler_service.app_session() as db:
        await load_plugins_from_disk(plugins_path, db)

    # 3. Game scanning
    from app.services.game_scanner import scan_and_register_games
    await scan_and_register_games()

    # 4. Start scheduler (rebuilds jobs from DB)
    if settings.scheduler_enabled:
        await scheduler_service.start()
        # Register daily cleanup
        await scheduler_service.register_cleanup_job()

    logger.info("Personal Hub backend ready.")

    yield

    # Shutdown
    logger.info("Personal Hub backend shutting down...")
    if scheduler_service.is_running:
        await scheduler_service.stop()


app = FastAPI(
    title="Personal Hub API",
    description="Single-admin personal aggregation portal",
    version=settings.app_version,
    lifespan=lifespan,
)

# CORS — in dev the frontend may run on a different port
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Mount API v1
from app.api.v1 import api_router  # noqa: E402

app.include_router(api_router, prefix="/api/v1")


@app.get("/", include_in_schema=False)
async def root():
    return {
        "name": "Personal Hub",
        "version": settings.app_version,
        "docs": "/docs",
    }