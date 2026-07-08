"""Application settings. Single source of truth for environment configuration."""

from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/config.py -> app -> backend -> repo root
REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql+psycopg://flightscout:flightscout@localhost:5432/flightscout"
    db_connect_timeout_seconds: int = 5
    gemini_api_key: str | None = None
    cache_dir: Path = REPO_ROOT / "data" / "cache"
    scraper_user_agent: str = (
        "FlightScout/0.1 (personal research project; contact via github)"
    )
    request_min_delay_seconds: float = 3.0
    request_max_delay_seconds: float = 6.0
    fbref_request_delay_seconds: float = 7.0
    fbref_base_url: str = "https://fbref.com"
    chrome_headless: bool = True
    chrome_binary_path: str | None = None

    @field_validator("gemini_api_key", mode="before")
    @classmethod
    def _blank_is_none(cls, v: str | None) -> str | None:
        return v or None


settings = Settings()
