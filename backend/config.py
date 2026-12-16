"""Configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    maintenance_lock_file: Path = Path("maintenance/state/write_lock")
    maintenance_mode: bool = False
    app_env: str = "development"
    database_url: str = "sqlite:///./room_booking.db"
    maintenance_key: str = "change-this-long-local-key"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()

