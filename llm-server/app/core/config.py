from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = Field(min_length=1)
    INTERNAL_API_KEY: str = Field(min_length=1)

    APP_SERVER_URL: str = "http://localhost:8000"
    WAKE_TIMEOUT_SECONDS: float = 3.0

    LLM_API_KEY: str = Field(min_length=1)

    # 작업 감독(supervisor)
    LLM_POLLER_ENABLED: bool = True
    LLM_POLL_INTERVAL_SECONDS: float = 3.0
    LLM_SUPERVISOR_MIN_INTERVAL_SECONDS: float = 0.5
    LLM_SUPERVISOR_TIMEOUT_SECONDS: float = 120.0
    LLM_JOB_TIMEOUT_MINUTES: int = 10
    LLM_JOB_MAX_ATTEMPTS: int = 4

    @property
    def app_wake_url(self) -> str:
        return f"{self.APP_SERVER_URL.rstrip('/')}/internal/llm/wake"


@lru_cache
def get_settings() -> Settings:
    return Settings()
