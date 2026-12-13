from collections.abc import Iterable
from datetime import UTC, datetime

import httpx
import pytest

from app.core.config import Settings
from app.modules.crawl import repository, service
from app.modules.crawl.google_rss import RssItem
from app.modules.crawl.repository import NewsRow
from app.modules.crawl.urls import normalize_url, url_hash

DECODE_DELAY = 0.7
CONTENT = "본문 " * 100
PUBLISHED = datetime(2024, 1, 1, 9, 0, tzinfo=UTC)


class FakeSession:
    def __init__(self, factory: "FakeSessionFactory") -> None:
        self._factory = factory

    async def __aenter__(self) -> "FakeSession":
        return self

    async def __aexit__(self, *exc: object) -> None:
        return None

    async def commit(self) -> None:
        self._factory.commits += 1


class FakeSessionFactory:
    def __init__(self) -> None:
        self.commits = 0

    def __call__(self) -> FakeSession:
        return FakeSession(self)


class FakeRepo:
    def __init__(self) -> None:
        self.known_originals: set[str] = set()
        self.known_hashes: set[str] = set()
        self.insert_result = True
        self.insert_fail_titles: set[str] = set()
        self.inserted: list[NewsRow] = []
        self.checked_originals: list[list[str]] = []


@pytest.fixture
def repo(monkeypatch: pytest.MonkeyPatch) -> FakeRepo:
    fake = FakeRepo()

    async def find_originals(session: object, urls: Iterable[str]) -> set[str]:
        urls = list(urls)
        fake.checked_originals.append(urls)
        return {u for u in urls if u in fake.known_originals}

    async def find_hashes(session: object, hashes: Iterable[str]) -> set[str]:
        return {h for h in hashes if h in fake.known_hashes}

    async def insert_news(session: object, row: NewsRow) -> bool:
        if row.title in fake.insert_fail_titles:
            raise RuntimeError("db down")
        fake.inserted.append(row)
        return fake.insert_result

    monkeypatch.setattr(repository, "find_existing_original_urls", find_originals)
    monkeypatch.setattr(repository, "find_existing_hashes", find_hashes)
    monkeypatch.setattr(repository, "insert_news", insert_news)
    return fake


def make_settings(*keywords: str) -> Settings:
    return Settings(
        _env_file=None,
        DATABASE_URL="postgresql+asyncpg://t@localhost/t",
        CRAWL_KEYWORDS=list(keywords or ["k1"]),
        CRAWL_DECODE_DELAY_SECONDS=DECODE_DELAY,
    )


def item(n: int, *, press: str | None = "언론사") -> RssItem:
    return RssItem(
        title=f"title{n}",
        link=f"https://news.google.com/rss/articles/id{n}",
        press=press,
        published_at=PUBLISHED,
    )


def publisher(n: int) -> str:
    return f"https://pub.example.com/a/{n}"


class Harness:
    def __init__(self, feeds: dict[str, list[RssItem] | Exception]) -> None:
        self.feeds = feeds
        self.decoded: list[str] = []
        self.decode_map: dict[str, str | None] = {}
        self.fetched: list[str] = []
        self.content: dict[str, str | None] = {}
        self.sleeps: list[float] = []
        self.factory = FakeSessionFactory()

    async def fetch_rss(self, http: object, keyword: str, *, when: str) -> list[RssItem]:
        feed = self.feeds[keyword]
        if isinstance(feed, Exception):
            raise feed
        return feed

    async def decode(self, http: object, link: str) -> str | None:
        self.decoded.append(link)
        return self.decode_map.get(link)

    async def fetch_content(self, http: object, url: str, *, min_length: int) -> str | None:
        self.fetched.append(url)
        return self.content.get(url, CONTENT)

    async def sleep(self, sec: float) -> None:
        self.sleeps.append(sec)

    async def run(self, settings: Settings) -> service.CrawlStats:
        async with httpx.AsyncClient() as http:
            return await service.crawl_once(
                http,
                self.factory,  # type: ignore[arg-type]
                settings,
                fetch_rss_fn=self.fetch_rss,
                decode_fn=self.decode,
                fetch_content_fn=self.fetch_content,
                sleep=self.sleep,
            )

    def decodes_to_publisher(self, *items: RssItem) -> None:
        for n, it in enumerate(items, start=1):
            self.decode_map[it.link] = publisher(n)


async def test_crawl_merges_same_link_across_keywords(repo: FakeRepo):
    a = item(1)
    h = Harness({"k1": [a], "k2": [a, item(2)]})
    h.decodes_to_publisher(a, item(2))

    stats = await h.run(make_settings("k1", "k2"))

    assert stats.rss_items == 2
    assert len(h.decoded) == 2


async def test_crawl_skips_known_original_url_without_decoding(repo: FakeRepo):
    a, b = item(1), item(2)
    repo.known_originals.add(a.link)
    h = Harness({"k1": [a, b]})
    h.decode_map[b.link] = publisher(2)

    stats = await h.run(make_settings())

    assert stats.known == 1
    assert h.decoded == [b.link]
    assert stats.inserted == 1


async def test_crawl_counts_decode_failure_and_inserts_nothing(repo: FakeRepo):
    h = Harness({"k1": [item(1)]})

    stats = await h.run(make_settings())

    assert stats.decode_failed == 1
    assert repo.inserted == []
    assert h.fetched == []


async def test_crawl_treats_decode_exception_as_decode_failure(repo: FakeRepo):
    h = Harness({"k1": [item(1), item(2)]})

    async def boom(http: object, link: str) -> str | None:
        if link.endswith("id1"):
            raise RuntimeError("x")
        return publisher(2)

    h.decode = boom  # type: ignore[method-assign]
    stats = await h.run(make_settings())

    assert stats.decode_failed == 1
    assert stats.inserted == 1


async def test_crawl_counts_second_link_with_same_normalized_url_as_duplicate(repo: FakeRepo):
    a, b = item(1), item(2)
    h = Harness({"k1": [a, b]})
    h.decode_map[a.link] = "https://Pub.example.com/a/1?utm_source=g"
    h.decode_map[b.link] = "https://pub.example.com/a/1#frag"

    stats = await h.run(make_settings())

    assert stats.inserted == 1
    assert stats.duplicate == 1
    assert len(h.fetched) == 1


async def test_crawl_counts_existing_hash_as_duplicate_without_fetching(repo: FakeRepo):
    a = item(1)
    h = Harness({"k1": [a]})
    h.decode_map[a.link] = publisher(1)
    repo.known_hashes.add(url_hash(normalize_url(publisher(1))))

    stats = await h.run(make_settings())

    assert stats.duplicate == 1
    assert h.fetched == []
    assert repo.inserted == []


async def test_crawl_counts_extract_failure_and_does_not_insert(repo: FakeRepo):
    a = item(1)
    h = Harness({"k1": [a]})
    h.decode_map[a.link] = publisher(1)
    h.content[normalize_url(publisher(1))] = None

    stats = await h.run(make_settings())

    assert stats.extract_failed == 1
    assert repo.inserted == []
    assert h.factory.commits == 0


async def test_crawl_counts_insert_conflict_as_duplicate(repo: FakeRepo):
    a = item(1)
    repo.insert_result = False
    h = Harness({"k1": [a]})
    h.decode_map[a.link] = publisher(1)

    stats = await h.run(make_settings())

    assert stats.duplicate == 1
    assert stats.inserted == 0


async def test_crawl_continues_when_one_keyword_fetch_raises(repo: FakeRepo):
    a = item(1)
    h = Harness({"bad": RuntimeError("429"), "good": [a]})
    h.decode_map[a.link] = publisher(1)

    stats = await h.run(make_settings("bad", "good"))

    assert stats.rss_failed_keywords == 1
    assert stats.inserted == 1


async def test_crawl_counts_error_and_continues_when_insert_raises(repo: FakeRepo):
    a, b = item(1), item(2)
    repo.insert_fail_titles.add(a.title)
    h = Harness({"k1": [a, b]})
    h.decodes_to_publisher(a, b)

    stats = await h.run(make_settings())

    assert stats.errors == 1
    assert stats.inserted == 1
    assert [r.title for r in repo.inserted] == [b.title]


async def test_crawl_commits_once_per_inserted_item(repo: FakeRepo):
    items = [item(1), item(2), item(3)]
    h = Harness({"k1": items})
    h.decodes_to_publisher(*items)

    stats = await h.run(make_settings())

    assert stats.inserted == 3
    assert h.factory.commits == 3


async def test_crawl_inserts_row_with_normalized_url_and_hash(repo: FakeRepo):
    a = item(1)
    h = Harness({"k1": [a]})
    h.decode_map[a.link] = "HTTPS://Pub.Example.com:443/a/1?utm_source=g&idxno=5#x"

    await h.run(make_settings())

    (row,) = repo.inserted
    expected_url = "https://pub.example.com/a/1?idxno=5"
    assert row == NewsRow(
        title=a.title,
        press="언론사",
        url=expected_url,
        url_hash=url_hash(expected_url),
        original_url=a.link,
        content=CONTENT,
        published_at=PUBLISHED,
    )


async def test_crawl_falls_back_to_url_host_when_press_is_none(repo: FakeRepo):
    a = item(1, press=None)
    h = Harness({"k1": [a]})
    h.decode_map[a.link] = publisher(1)

    await h.run(make_settings())

    assert repo.inserted[0].press == "pub.example.com"


async def test_crawl_sleeps_between_decodes_but_not_before_first(repo: FakeRepo):
    items = [item(1), item(2), item(3)]
    h = Harness({"k1": items})
    h.decodes_to_publisher(*items)

    await h.run(make_settings())

    assert h.sleeps == [DECODE_DELAY, DECODE_DELAY]


async def test_crawl_does_not_sleep_for_single_candidate(repo: FakeRepo):
    a = item(1)
    h = Harness({"k1": [a]})
    h.decode_map[a.link] = publisher(1)

    await h.run(make_settings())

    assert h.sleeps == []
