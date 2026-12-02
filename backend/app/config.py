from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str
    gemini_api_key: SecretStr
    gemini_model: str = "gemini-2.5-flash"

    llm_timeout_seconds: int = 20
    llm_max_retries: int = 1


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()