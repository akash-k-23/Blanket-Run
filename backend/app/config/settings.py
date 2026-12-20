"""Unified settings bridge for Member 3 (`shelters`) backed by `app.core.config`."""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    weather_api_base_url: str = "https://api.open-meteo.com/v1/forecast"
    weather_archive_api_base_url: str = "https://archive-api.open-meteo.com/v1/archive"
    weather_timeout_seconds: float = 8.0
    weather_stale_threshold_minutes: int = 360
    weather_cache_max_entries: int = 256
    weather_fallback_to_mock: bool = False

    # Demo Cold-Night thresholds (°C) aligned with architecture/09_COLD_NIGHT_TRIGGER_DESIGN.md
    cold_night_critical_temp_c: float = 4.0
    cold_night_high_temp_c: float = 8.0
    cold_night_moderate_temp_c: float = 12.0


@lru_cache
def get_settings() -> Settings:
    return Settings()
