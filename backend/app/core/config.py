"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Strongly typed runtime configuration for ReturnRadar."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "ReturnRadar"
    app_version: str = "0.1.0"
    environment: str = "development"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"

    database_url: str = (
        "postgresql+psycopg://returnradar:returnradar@127.0.0.1:5432/returnradar"
    )
    test_database_url: str = (
        "postgresql+psycopg://returnradar:returnradar@127.0.0.1:5432/returnradar_test"
    )
    db_pool_size: int = 10
    db_max_overflow: int = 20

    redis_url: str = "redis://127.0.0.1:6379/0"
    cache_ttl_seconds: int = 120

    jwt_secret_key: str = Field(
        default="change-me-in-production-returnradar-secret-key-min-32-chars"
    )
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 45
    refresh_token_expire_days: int = 7

    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )
    rate_limit_per_minute: int = 180

    upload_dir: Path = Path("uploads")
    artifacts_dir: Path = Path("artifacts")
    max_upload_mb: int = 10

    synthetic_data_label: str = "SYNTHETIC_TEST_DATA"
    default_return_window_days: int = 30
    high_return_rate_threshold: float = 0.15
    anomaly_zscore_threshold: float = 2.5


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
