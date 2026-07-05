"""AsyncIOScheduler service — manages source fetch jobs and cleanup tasks."""

import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from sqlalchemy import select

from app.core.config import get_settings
from app.core.db import AsyncSessionLocal
from app.models.fetch_task import FetchTask
from app.models.source import Source
from app.services.article_store import store_articles

logger = logging.getLogger(__name__)
settings = get_settings()


class SchedulerService:
    """Single AsyncIOScheduler instance, lazily started."""

    def __init__(self) -> None:
        self._scheduler: AsyncIOScheduler | None = None
        self._lock = asyncio.Lock()

    @property
    def is_running(self) -> bool:
        return self._scheduler is not None and self._scheduler.running

    async def start(self) -> None:
        """Start scheduler if not running, rebuild jobs from DB."""
        async with self._lock:
            if self.is_running:
                logger.info("Scheduler already running, rebuilding jobs.")
                self._remove_all_jobs()
            else:
                self._scheduler = AsyncIOScheduler(timezone=settings.timezone)
                self._scheduler.start()
                logger.info("AsyncIOScheduler started.")

            await self._rebuild_all_jobs()

    async def stop(self) -> None:
        async with self._lock:
            if self._scheduler and self._scheduler.running:
                self._scheduler.shutdown(wait=False)
                logger.info("Scheduler stopped.")
            self._scheduler = None
        # hot-news-spotlight: release the lazily-launched chromium
        # instance so the docker container can exit cleanly. Safe no-op
        # when playwright was never started.
        try:
            from app.fetchers.playwright import PlaywrightFetcher
            await PlaywrightFetcher.close()
        except Exception as e:  # pragma: no cover - shutdown best-effort
            logger.warning("Playwright shutdown error: %s", e)

    def _remove_all_jobs(self) -> None:
        if self._scheduler:
            for job in self._scheduler.get_jobs():
                self._scheduler.remove_job(job.id)

    async def _rebuild_all_jobs(self) -> None:
        """Read all enabled Sources and register jobs."""
        assert self._scheduler is not None
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(Source).where(
                    Source.enabled == True,  # noqa: E712
                    Source.refresh_interval_seconds > 0,
                )
            )
            sources = result.scalars().all()
            for source in sources:
                self.add_source_job(source.id, source.refresh_interval_seconds)
                # Trigger one catch-up fetch on startup
                asyncio.create_task(self._run_fetch(source.id))

    def add_source_job(self, source_id: int, interval_seconds: int) -> None:
        if not self._scheduler or interval_seconds <= 0:
            return
        job_id = f"source:{source_id}"
        try:
            self._scheduler.remove_job(job_id)
        except Exception:
            pass
        self._scheduler.add_job(
            self._run_fetch,
            trigger=IntervalTrigger(seconds=interval_seconds),
            args=[source_id],
            id=job_id,
            replace_existing=True,
            max_instances=1,
            coalesce=True,
            misfire_grace_time=60,
        )
        logger.info(
            "Scheduled source %s every %s seconds", source_id, interval_seconds
        )

    def remove_source_job(self, source_id: int) -> None:
        if not self._scheduler:
            return
        job_id = f"source:{source_id}"
        try:
            self._scheduler.remove_job(job_id)
            logger.info("Removed schedule for source %s", source_id)
        except Exception:
            pass

    async def _run_fetch(self, source_id: int) -> None:
        """Fetch one source; resilient against exceptions."""
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(Source).where(Source.id == source_id))
            source = result.scalar_one_or_none()
            if source is None or not source.enabled:
                return

            # Record task
            task = FetchTask(
                source_id=source_id,
                status="running",
                started_at=datetime.now(timezone.utc),
            )
            session.add(task)
            await session.commit()
            await session.refresh(task)

            try:
                from app.fetchers.registry import get_fetcher
                fetcher = get_fetcher(source.type)
                items = await fetcher.fetch(source.config)
                inserted, updated = await store_articles(
                    session, source.plugin_id, source_id, items
                )
                source.last_fetched_at = datetime.now(timezone.utc)
                source.last_status = "success"
                source.last_error = None
                # hot-news-spotlight: success clears the failure counter
                source.consecutive_failures = 0
                task.status = "success"
                task.success_count = len(items)
                task.inserted_count = inserted
                task.updated_count = updated
                task.finished_at = datetime.now(timezone.utc)
                await session.commit()
                logger.info(
                    "Fetched source %s: %d items (inserted=%d updated=%d)",
                    source_id,
                    len(items),
                    inserted,
                    updated,
                )
            except Exception as e:
                logger.exception("Fetch failed for source %s", source_id)
                source.last_status = "failed"
                source.last_error = str(e)[:1000]
                # hot-news-spotlight: bump the failure counter
                source.consecutive_failures = (source.consecutive_failures or 0) + 1
                task.status = "failed"
                task.error_message = str(e)[:1000]
                task.finished_at = datetime.now(timezone.utc)
                await session.commit()

                # hot-news-spotlight: failed → maybe fallback to playwright.
                # We only trigger after consecutive_failures >= 2 so a
                # transient blip doesn't spin up chromium. We also
                # honor source.fallback_enabled as an operator gate.
                if (
                    source.consecutive_failures >= 2
                    and source.fallback_enabled
                    and source.type in ("html", "api")
                ):
                    try:
                        logger.info(
                            "Source %s: falling back to playwright after %d failures",
                            source_id,
                            source.consecutive_failures,
                        )
                        from app.fetchers.registry import get_fetcher
                        pw_fetcher = get_fetcher("playwright")
                        items = await pw_fetcher.fetch(source.config)
                        inserted, updated = await store_articles(
                            session, source.plugin_id, source_id, items
                        )
                        source.last_fetched_at = datetime.now(timezone.utc)
                        source.last_status = "success"
                        source.last_error = None
                        source.consecutive_failures = 0
                        task.status = "success_fallback"
                        task.success_count = len(items)
                        task.inserted_count = inserted
                        task.updated_count = updated
                        task.error_message = None
                        task.finished_at = datetime.now(timezone.utc)
                        await session.commit()
                        logger.info(
                            "Playwright fallback succeeded for source %s: %d items",
                            source_id,
                            len(items),
                        )
                    except Exception as fe:
                        logger.exception(
                            "Playwright fallback also failed for source %s", source_id
                        )
                        source.last_status = "failed"
                        source.last_error = f"fallback: {fe}"[:1000]
                        # Keep the bumped counter so a future run can
                        # try fallback again (no third-tier fallback).
                        task.status = "failed"
                        task.error_message = (
                            (task.error_message or "")
                            + f" | fallback: {fe}"
                        )[:1000]
                        task.finished_at = datetime.now(timezone.utc)
                        await session.commit()

    async def register_cleanup_job(self) -> None:
        """Daily cleanup of old articles."""
        if not self._scheduler:
            return
        self._scheduler.add_job(
            self._run_cleanup,
            trigger=IntervalTrigger(hours=24),
            id="cleanup:articles",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )
        logger.info("Registered daily article cleanup job.")

    async def _run_cleanup(self) -> None:
        from app.models.article import Article
        from datetime import timedelta

        async with AsyncSessionLocal() as session:
            cutoff = datetime.now(timezone.utc) - timedelta(
                days=settings.article_retention_days
            )
            from sqlalchemy import delete as sql_delete

            result = await session.execute(
                sql_delete(Article).where(Article.fetched_at < cutoff)
            )
            await session.commit()
            logger.info("Cleaned up %d old articles", result.rowcount or 0)

    @asynccontextmanager
    async def app_session(self):
        """Context manager for ad-hoc DB sessions outside HTTP request scope."""
        async with AsyncSessionLocal() as session:
            yield session


scheduler_service = SchedulerService()