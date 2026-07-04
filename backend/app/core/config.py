"""Pydantic Settings — load all config from env / .env."""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # App
    app_version: str = "0.1.0"
    timezone: str = "Asia/Shanghai"
    log_level: str = "INFO"

    # Security
    jwt_secret: str = Field(
        default="dev-only-change-me-in-production-please-use-openssl-rand-base64-48"
    )
    jwt_algorithm: Literal["HS256", "HS384", "HS512"] = "HS256"
    access_token_ttl_minutes: int = 480
    refresh_token_ttl_days: int = 30

    # MySQL
    mysql_host: str = "localhost"
    mysql_port: int = 3306
    mysql_user: str = "personal_hub"
    mysql_password: str = "personal_hub_dev_password"
    mysql_database: str = "personal_hub"

    # Backend
    backend_host: str = "0.0.0.0"
    backend_port: int = 8000

    # Content aggregator
    article_retention_days: int = 30
    scheduler_enabled: bool = True

    # Paths
    plugins_dir: str = "plugins"
    data_dir: str = "data"

    # External services — AMap (高德地图)
    # https://lbs.amap.com/dev/key/app — single Key works for both REST
    # and JS API; users can split into separate Keys if quota requires.
    amap_rest_key: str = ""
    amap_web_js_key: str = ""

    @property
    def database_url(self) -> str:
        return (
            f"mysql+aiomysql://{self.mysql_user}:{self.mysql_password}"
            f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_database}"
            f"?charset=utf8mb4"
        )

    @property
    def sync_database_url(self) -> str:
        """Used by Alembic — needs sync driver."""
        return (
            f"mysql+pymysql://{self.mysql_user}:{self.mysql_password}"
            f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_database}"
            f"?charset=utf8mb4"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()