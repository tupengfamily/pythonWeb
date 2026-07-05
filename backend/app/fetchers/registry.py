"""Fetcher registry — dispatch by type, support custom Python adapters."""

import importlib
import logging
from typing import Any

from app.fetchers.api import APIFetcher
from app.fetchers.base import Fetcher
from app.fetchers.gaode import GaodeAroundFetcher
from app.fetchers.html import HTMLFetcher
from app.fetchers.playwright import instance as PlaywrightFetcherInstance
from app.fetchers.rss import RSSFetcher

logger = logging.getLogger(__name__)


class FetcherRegistry:
    def __init__(self) -> None:
        self._built_in: dict[str, Fetcher] = {
            "rss": RSSFetcher(),
            "html": HTMLFetcher(),
            "api": APIFetcher(),
            "gaode-around": GaodeAroundFetcher(),
            # playwright is registered lazily-by-default (module-level
            # singleton). Source.type="playwright" is not user-facing;
            # it's only set internally by SchedulerService on the
            # fallback path — Sources created through the admin UI
            # never expose this type.
            "playwright": PlaywrightFetcherInstance,
        }
        self._custom: dict[str, Fetcher] = {}

    def register(self, fetcher: Fetcher) -> None:
        if not fetcher.type_name:
            raise ValueError("Fetcher must declare type_name")
        self._custom[fetcher.type_name] = fetcher
        logger.info("Registered custom fetcher: %s", fetcher.type_name)

    def load_custom_from_path(self, module_path: str, attr_name: str = "fetcher") -> None:
        """Load a custom fetcher from a Python module path (e.g. 'plugins.hot-news.fetchers')."""
        try:
            module = importlib.import_module(module_path)
            fetcher_obj = getattr(module, attr_name)
            if isinstance(fetcher_obj, Fetcher):
                self.register(fetcher_obj)
            else:
                # Maybe the module exports an instance
                fetcher_cls = getattr(module, "Fetcher", None)
                if fetcher_cls and issubclass(fetcher_cls, Fetcher):
                    self.register(fetcher_cls())
                else:
                    logger.warning(
                        "Custom fetcher module %s has no usable Fetcher instance/class",
                        module_path,
                    )
        except ImportError as e:
            logger.warning("Could not import custom fetcher %s: %s", module_path, e)

    def get(self, type_name: str) -> Fetcher:
        if type_name in self._custom:
            return self._custom[type_name]
        if type_name in self._built_in:
            return self._built_in[type_name]
        raise ValueError(f"No fetcher registered for type '{type_name}'")


_registry = FetcherRegistry()


def get_fetcher(type_name: str) -> Fetcher:
    return _registry.get(type_name)


def get_registry() -> FetcherRegistry:
    return _registry