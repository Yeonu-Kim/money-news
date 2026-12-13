"""LLM 작업 연동"""

import asyncio
import contextlib
import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import httpx

from app.core.config import get_settings
from app.core.signals import Signal, SignalConsumer, SignalTicker
from app.core.wake import HttpWaker

logger = logging.getLogger(__name__)
settings = get_settings()

dispatch_signal = Signal()
apply_signal = Signal()


async def dispatch_once(waker: HttpWaker) -> None:
    # TODO: 아직 등록 안 된 요청(정본: 앱 테이블)을 llm_jobs 에 INSERT, 넣은 게 있으면 waker.wake()
    return None


async def apply_once() -> None:
    # TODO: llm_jobs 에서 status IN (done, dead) AND sinked_at IS NULL 을
    #       FOR UPDATE SKIP LOCKED 로 잡아 앱 테이블에 반영하고 sinked_at 을 찍는다.
    #       실패 시 apply_attempts += 1.
    return None


@asynccontextmanager
async def llm_consumer_lifespan() -> AsyncGenerator[None, None]:
    if not settings.LLM_CONSUMER_ENABLED:
        logger.info("llm consumer disabled")
        yield
        return

    async with httpx.AsyncClient() as http:
        waker = HttpWaker(
            http,
            url=settings.llm_wake_url,
            secret=settings.INTERNAL_API_KEY,
            timeout=settings.WAKE_TIMEOUT_SECONDS,
        )
        consumers = [
            SignalConsumer(
                dispatch_signal,
                lambda: dispatch_once(waker),
                name="llm_dispatch",
                min_interval=settings.LLM_CONSUMER_MIN_INTERVAL_SECONDS,
                timeout=settings.LLM_CONSUMER_TIMEOUT_SECONDS,
            ),
            SignalConsumer(
                apply_signal,
                apply_once,
                name="llm_apply",
                min_interval=settings.LLM_CONSUMER_MIN_INTERVAL_SECONDS,
                timeout=settings.LLM_CONSUMER_TIMEOUT_SECONDS,
            ),
        ]
        ticker = SignalTicker(
            [dispatch_signal, apply_signal], interval=settings.LLM_POLL_INTERVAL_SECONDS
        )

        consumer_tasks = [asyncio.create_task(c.run_forever()) for c in consumers]
        ticker_task = asyncio.create_task(ticker.run_forever())
        dispatch_signal.set()
        apply_signal.set()
        try:
            yield
        finally:
            # ticker 를 먼저 멈춰야 종료 중인 consumer 를 다시 깨우지 않는다.
            for task in (ticker_task, *consumer_tasks):
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task
