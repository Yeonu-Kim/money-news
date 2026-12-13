"""한 회차 수집: RSS → (중복 제외) → Google 링크 디코딩 → 본문 추출 → news INSERT(rawed).

- 본문을 못 얻은 기사는 저장하지 않는다. 다음 회차 RSS 에 남아 있으면 다시 시도된다.
- 항목마다 따로 commit 한다. 한 건이 실패해도 회차 전체가 날아가지 않게 하기 위해서다.
- 디코딩은 Google 한 곳으로 가는 요청이라 순차 + 간격을 두고, 본문 추출은 언론사별로 흩어지므로
  Semaphore 로 동시 요청 수만 제한해 디코딩과 겹쳐 돌린다.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass
from urllib.parse import urlsplit

import httpx
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.modules.crawl import repository
from app.modules.crawl.extractor import fetch_content
from app.modules.crawl.google_decoder import decode_google_news_url
from app.modules.crawl.google_rss import RssItem, fetch_rss
from app.modules.crawl.repository import NewsRow
from app.modules.crawl.urls import normalize_url, url_hash

logger = logging.getLogger(__name__)

FetchRss = Callable[..., Awaitable[list[RssItem]]]
Decode = Callable[[httpx.AsyncClient, str], Awaitable[str | None]]
FetchContent = Callable[..., Awaitable[str | None]]
Sleep = Callable[[float], Awaitable[None]]


@dataclass
class CrawlStats:
    rss_failed_keywords: int = 0
    rss_items: int = 0  # 키워드 간 중복을 합친 뒤의 항목 수
    known: int = 0  # original_url 이 이미 있어 건너뜀
    decode_failed: int = 0
    duplicate: int = 0  # 정규화 URL 해시가 이미 있음(또는 이번 회차에 이미 처리)
    extract_failed: int = 0
    inserted: int = 0
    errors: int = 0


async def _collect_rss(
    http: httpx.AsyncClient, settings: Settings, stats: CrawlStats, fetch: FetchRss
) -> dict[str, RssItem]:
    items: dict[str, RssItem] = {}
    for keyword in settings.CRAWL_KEYWORDS:
        try:
            found = await fetch(http, keyword, when=settings.CRAWL_RSS_WHEN)
        except Exception as exc:  # 키워드 하나의 실패가 회차를 멈추지 않게
            stats.rss_failed_keywords += 1
            logger.warning("rss fetch failed: %s (%s)", keyword, exc)
            continue
        for item in found:
            items.setdefault(item.link, item)
    stats.rss_items = len(items)
    return items


async def _fetch_and_store(
    *,
    http: httpx.AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
    item: RssItem,
    url: str,
    hashed: str,
    semaphore: asyncio.Semaphore,
    stats: CrawlStats,
    fetch: FetchContent,
) -> None:
    try:
        async with semaphore:
            content = await fetch(http, url, min_length=settings.CRAWL_MIN_CONTENT_LENGTH)
        if content is None:
            stats.extract_failed += 1
            return
        row = NewsRow(
            title=item.title,
            press=item.press or (urlsplit(url).hostname or "unknown"),
            url=url,
            url_hash=hashed,
            original_url=item.link,
            content=content,
            published_at=item.published_at,
        )
        async with session_factory() as session:
            inserted = await repository.insert_news(session, row)
            await session.commit()
        if inserted:
            stats.inserted += 1
        else:
            stats.duplicate += 1
    except Exception:
        stats.errors += 1
        logger.exception("store failed: %s", url)


async def crawl_once(
    http: httpx.AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
    *,
    fetch_rss_fn: FetchRss = fetch_rss,
    decode_fn: Decode = decode_google_news_url,
    fetch_content_fn: FetchContent = fetch_content,
    sleep: Sleep = asyncio.sleep,
) -> CrawlStats:
    stats = CrawlStats()
    items = await _collect_rss(http, settings, stats, fetch_rss_fn)

    async with session_factory() as session:
        known = await repository.find_existing_original_urls(session, items.keys())
    stats.known = len(known)
    candidates = [item for link, item in items.items() if link not in known]

    semaphore = asyncio.Semaphore(settings.CRAWL_FETCH_CONCURRENCY)
    seen_hashes: set[str] = set()
    # TaskGroup: 회차가 타임아웃으로 취소되면 진행 중인 본문 추출도 함께 취소된다.
    # 자식은 예외를 밖으로 던지지 않는다(_fetch_and_store 가 전부 잡음).
    async with asyncio.TaskGroup() as tg:
        for index, item in enumerate(candidates):
            if index:
                await sleep(settings.CRAWL_DECODE_DELAY_SECONDS)
            try:
                publisher_url = await decode_fn(http, item.link)
            except Exception:
                logger.exception("decode failed: %s", item.link)
                publisher_url = None
            if not publisher_url:
                stats.decode_failed += 1
                continue

            url = normalize_url(publisher_url)
            hashed = url_hash(url)
            if hashed in seen_hashes:
                stats.duplicate += 1
                continue
            seen_hashes.add(hashed)
            try:
                async with session_factory() as session:
                    exists = bool(await repository.find_existing_hashes(session, [hashed]))
            except Exception:
                stats.errors += 1
                logger.exception("hash lookup failed: %s", url)
                continue
            if exists:
                stats.duplicate += 1
                continue

            tg.create_task(
                _fetch_and_store(
                    http=http,
                    session_factory=session_factory,
                    settings=settings,
                    item=item,
                    url=url,
                    hashed=hashed,
                    semaphore=semaphore,
                    stats=stats,
                    fetch=fetch_content_fn,
                )
            )

    logger.info("crawl finished: %s", asdict(stats))
    if stats.rss_items and stats.decode_failed == len(candidates) and candidates:
        logger.error("all google decodes failed — the decoding endpoint may have changed")
    return stats
