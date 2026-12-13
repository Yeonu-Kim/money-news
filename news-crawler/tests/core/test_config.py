import pytest
from pydantic import ValidationError

from app.core.config import DEFAULT_KEYWORDS, Settings


def test_settings_requires_database_url(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_settings_rejects_empty_database_url(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("DATABASE_URL", "")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_settings_reads_database_url_and_defaults(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://u@h/d")
    settings = Settings(_env_file=None)
    assert settings.DATABASE_URL == "postgresql+asyncpg://u@h/d"
    assert settings.CRAWL_KEYWORDS == DEFAULT_KEYWORDS
    assert settings.CRAWL_TIMEOUT_SECONDS < settings.CRAWL_INTERVAL_SECONDS
