import pytest
from pydantic import ValidationError

from app.core.config import Settings

REQUIRED = {
    "DATABASE_URL": "postgresql+asyncpg://u:p@localhost/llm",
    "INTERNAL_API_KEY": "secret",
}
DEFAULT_POLL_INTERVAL = 3.0


@pytest.mark.parametrize("missing", sorted(REQUIRED))
def test_settings_missing_required_raises_with_field_name(monkeypatch, missing):
    for key, value in REQUIRED.items():
        monkeypatch.setenv(key, value)
    monkeypatch.delenv(missing)

    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None)

    assert missing in str(exc_info.value)


def test_settings_loads_required_and_applies_optional_defaults(monkeypatch):
    for key, value in REQUIRED.items():
        monkeypatch.setenv(key, value)
    monkeypatch.delenv("LLM_POLL_INTERVAL_SECONDS", raising=False)

    settings = Settings(_env_file=None)

    assert settings.INTERNAL_API_KEY == "secret"
    assert settings.LLM_POLL_INTERVAL_SECONDS == DEFAULT_POLL_INTERVAL
