import httpx
import pytest
from fastapi import FastAPI

from app.modules.llm_jobs.consumers import apply_signal as wake_signal
from app.modules.llm_jobs.router import router
from tests.conftest import TEST_INTERNAL_KEY

WAKE_URL = "/internal/llm/wake"
WRONG_KEY = "change-me"


@pytest.fixture
def client() -> httpx.AsyncClient:
    # lifespan(consumer/ticker) 없이 라우터만 담은 작은 앱으로 테스트한다.
    app = FastAPI()
    app.include_router(router)
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


@pytest.fixture(autouse=True)
def _clear_signal():
    wake_signal.clear()
    yield
    wake_signal.clear()


async def test_wake_with_valid_key_returns_202_and_sets_signal(client):
    async with client:
        res = await client.post(WAKE_URL, headers={"X-Internal-Key": TEST_INTERNAL_KEY})

    assert res.status_code == 202
    assert wake_signal.is_set()


async def test_wake_with_wrong_key_returns_401_and_keeps_signal_clear(client):
    async with client:
        res = await client.post(WAKE_URL, headers={"X-Internal-Key": WRONG_KEY})

    assert res.status_code == 401
    assert not wake_signal.is_set()


async def test_wake_without_header_returns_401_and_keeps_signal_clear(client):
    async with client:
        res = await client.post(WAKE_URL)

    assert res.status_code == 401
    assert not wake_signal.is_set()
