"""수집 워커: 기동 직후 1회, 그 뒤 CRAWL_INTERVAL_SECONDS 마다 crawl_once 를 돌린다."""

import asyncio
import contextlib
import logging

import httpx

from app.core.config import Settings
from app.core.database import SessionLocal
from app.core.signals import Signal, SignalConsumer, SignalTicker
from app.modules.crawl.service import CrawlStats, crawl_once

logger = logging.getLogger(__name__)

crawl_signal = Signal()

# 같은 회차가 연달아 돌지 않게 하는 최소 간격
MIN_RUN_INTERVAL_SECONDS = 60.0


def build_http_client(settings: Settings) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        headers={
            "User-Agent": settings.CRAWL_USER_AGENT,
            "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.8",
        },
        timeout=settings.CRAWL_HTTP_TIMEOUT_SECONDS,
        limits=httpx.Limits(max_connections=settings.CRAWL_FETCH_CONCURRENCY + 5),
    )


async def run_once(settings: Settings) -> CrawlStats:
    async with build_http_client(settings) as http:
        async with asyncio.timeout(settings.CRAWL_TIMEOUT_SECONDS):
            return await crawl_once(http, SessionLocal, settings)


async def run_forever(settings: Settings, stop: asyncio.Event) -> None:
    async with build_http_client(settings) as http:
        consumer = SignalConsumer(
            crawl_signal,
            lambda: crawl_once(http, SessionLocal, settings),
            name="news_crawl",
            min_interval=MIN_RUN_INTERVAL_SECONDS,
            timeout=settings.CRAWL_TIMEOUT_SECONDS,
        )
        ticker = SignalTicker([crawl_signal], interval=settings.CRAWL_INTERVAL_SECONDS)
        consumer_task = asyncio.create_task(consumer.run_forever())
        ticker_task = asyncio.create_task(ticker.run_forever())
        crawl_signal.set()
        logger.info(
            "news crawler started: %d keywords, every %ss",
            len(settings.CRAWL_KEYWORDS),
            settings.CRAWL_INTERVAL_SECONDS,
        )
        try:
            await stop.wait()
        finally:
            # ticker 를 먼저 멈춰야 종료 중인 consumer 를 다시 깨우지 않는다.
            for task in (ticker_task, consumer_task):
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task
            logger.info("news crawler stopped")
