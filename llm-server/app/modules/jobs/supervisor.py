"""LLM 작업 감독"""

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

supervisor_signal = Signal()


async def supervise_once(waker: HttpWaker) -> None:
    # TODO: timeout 정리 → claim → LLM 호출 → done/failed/dead 마감 → 마감한 게 있으면 waker.wake()
    return None


@asynccontextmanager
async def supervisor_lifespan() -> AsyncGenerator[None, None]:
    if not settings.LLM_POLLER_ENABLED:
        logger.info("llm supervisor disabled")
        yield
        return

    async with httpx.AsyncClient() as http:
        waker = HttpWaker(
            http,
            url=settings.app_wake_url,
            secret=settings.INTERNAL_API_KEY,
            timeout=settings.WAKE_TIMEOUT_SECONDS,
        )
        consumer = SignalConsumer(
            supervisor_signal,
            lambda: supervise_once(waker),
            name="llm_supervisor",
            min_interval=settings.LLM_SUPERVISOR_MIN_INTERVAL_SECONDS,
            timeout=settings.LLM_SUPERVISOR_TIMEOUT_SECONDS,
        )
        ticker = SignalTicker([supervisor_signal], interval=settings.LLM_POLL_INTERVAL_SECONDS)

        consumer_task = asyncio.create_task(consumer.run_forever())
        ticker_task = asyncio.create_task(ticker.run_forever())
        supervisor_signal.set()
        try:
            yield
        finally:
            for task in (ticker_task, consumer_task):
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task
