"""news 테이블 접근 (SELECT · INSERT 만). commit 은 service 가 한다.

스키마 주인은 app-server(Alembic, app-server/app/modules/news/models.py) 다.
아래 Table 은 이 섹터가 쓰는 컬럼만 옮겨 적은 미러이고, 테이블을 만들거나 바꾸지 않는다.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import BigInteger, Column, DateTime, MetaData, String, Table, Text, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

STATUS_RAWED = "rawed"

_metadata = MetaData()
news = Table(
    "news",
    _metadata,
    Column("id", BigInteger, primary_key=True),
    Column("title", Text, nullable=False),
    Column("press", String(100), nullable=False),
    Column("url", Text, nullable=False),
    Column("url_hash", String(64), nullable=False),
    Column("original_url", Text, nullable=False),
    Column("content", Text, nullable=False),
    Column("published_at", DateTime(timezone=True)),
    Column("status", String(20), nullable=False),
)


@dataclass(frozen=True)
class NewsRow:
    title: str
    press: str
    url: str
    url_hash: str
    original_url: str
    content: str
    published_at: datetime | None


async def find_existing_original_urls(session: AsyncSession, urls: Iterable[str]) -> set[str]:
    urls = list(urls)
    if not urls:
        return set()
    result = await session.execute(select(news.c.original_url).where(news.c.original_url.in_(urls)))
    return set(result.scalars())


async def find_existing_hashes(session: AsyncSession, hashes: Iterable[str]) -> set[str]:
    hashes = list(hashes)
    if not hashes:
        return set()
    result = await session.execute(select(news.c.url_hash).where(news.c.url_hash.in_(hashes)))
    return set(result.scalars())


async def insert_news(session: AsyncSession, row: NewsRow) -> bool:
    """status=rawed 로 넣는다. url_hash 가 이미 있으면 아무것도 하지 않고 False."""
    stmt = (
        insert(news)
        .values(
            title=row.title,
            press=row.press[:100],
            url=row.url,
            url_hash=row.url_hash,
            original_url=row.original_url,
            content=row.content,
            published_at=row.published_at,
            status=STATUS_RAWED,
        )
        .on_conflict_do_nothing(index_elements=["url_hash"])
        .returning(news.c.id)
    )
    result = await session.execute(stmt)
    return result.scalar_one_or_none() is not None
