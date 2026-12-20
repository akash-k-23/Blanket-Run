from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Blanket Run - Warm Chain"

    mongodb_uri: str = "mongodb://127.0.0.1:27017"
    mongodb_db_name: str = "blanket_run"
    mongodb_transactions_enabled: str = "auto"

    jwt_secret_key: SecretStr
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    otp_secret_key: SecretStr | None = None

    cors_origins: str = "http://localhost:5173"
    powertools_service_name: str = "blanket-run-api"
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()
