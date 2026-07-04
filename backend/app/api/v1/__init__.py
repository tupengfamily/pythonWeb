"""Aggregate all v1 routers."""

from fastapi import APIRouter

from app.api.v1 import (
    articles,
    auth,
    backup,
    explore,
    fetch_tasks,
    games,
    health,
    plugins,
    settings as settings_api,
    sites,
    sources,
    themes,
    todos,
)

api_router = APIRouter()

# Order matters for OpenAPI display, but no functional impact
api_router.include_router(health.router, tags=["health"])
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(settings_api.router, prefix="/settings", tags=["settings"])
api_router.include_router(themes.router, prefix="/themes", tags=["themes"])
api_router.include_router(plugins.router, prefix="/plugins", tags=["plugins"])
api_router.include_router(sources.router, prefix="/sources", tags=["sources"])
api_router.include_router(articles.router, prefix="/articles", tags=["articles"])
api_router.include_router(fetch_tasks.router, prefix="/fetch-tasks", tags=["fetch-tasks"])
api_router.include_router(sites.router, prefix="/sites", tags=["sites"])
api_router.include_router(games.router, prefix="/games", tags=["games"])
api_router.include_router(backup.router, prefix="/backup", tags=["backup"])
api_router.include_router(explore.router, prefix="/explore", tags=["explore"])
api_router.include_router(todos.router, prefix="/todos", tags=["todos"])