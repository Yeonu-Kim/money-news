from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = Field(min_length=1)
    INTERNAL_API_KEY: str = Field(min_length=1)

    LLM_SERVER_URL: str = "http://localhost:8001"
    WAKE_TIMEOUT_SECONDS: float = 3.0

    # LLM 작업 consumer
    LLM_CONSUMER_ENABLED: bool = True
    LLM_POLL_INTERVAL_SECONDS: float = 3.0
    LLM_CONSUMER_MIN_INTERVAL_SECONDS: float = 0.5
    LLM_CONSUMER_TIMEOUT_SECONDS: float = 30.0

    CORS_ORIGINS: list[str] = ["http://localhost:5173"]

    @property
    def llm_wake_url(self) -> str:
        return f"{self.LLM_SERVER_URL.rstrip('/')}/internal/wake"


@lru_cache
def get_settings() -> Settings:
    return Settings()
