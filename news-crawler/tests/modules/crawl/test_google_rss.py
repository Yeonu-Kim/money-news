from datetime import UTC, datetime

import httpx
import pytest

from app.modules.crawl.google_rss import RSS_SEARCH_URL, build_query, fetch_rss, parse_rss


def _rss(*items: str) -> bytes:
    body = "".join(items)
    return f'<?xml version="1.0" encoding="UTF-8"?><rss><channel>{body}</channel></rss>'.encode()


def _item(title: str | None, link: str | None, source: str | None, pub: str | None) -> str:
    parts = []
    if title is not None:
        parts.append(f"<title>{title}</title>")
    if link is not None:
        parts.append(f"<link>{link}</link>")
    if source is not None:
        parts.append(f"<source>{source}</source>")
    if pub is not None:
        parts.append(f"<pubDate>{pub}</pubDate>")
    return f"<item>{''.join(parts)}</item>"


PUB = "Mon, 01 Jan 2024 09:30:00 GMT"
LINK = "https://news.google.com/rss/articles/abc?oc=5"


def test_parse_rss_strips_press_suffix_when_it_matches_source():
    items = parse_rss(_rss(_item("코스피 상승 - 한국경제", LINK, "한국경제", PUB)))
    assert items[0].title == "코스피 상승"
    assert items[0].press == "한국경제"


def test_parse_rss_keeps_title_when_suffix_differs_from_source():
    items = parse_rss(_rss(_item("코스피 상승 - 다른언론", LINK, "한국경제", PUB)))
    assert items[0].title == "코스피 상승 - 다른언론"


def test_parse_rss_keeps_title_when_source_missing():
    items = parse_rss(_rss(_item("코스피 상승 - 한국경제", LINK, None, PUB)))
    assert items[0].title == "코스피 상승 - 한국경제"
    assert items[0].press is None


def test_parse_rss_parses_pubdate_as_timezone_aware():
    items = parse_rss(_rss(_item("t - p", LINK, "p", PUB)))
    assert items[0].published_at == datetime(2024, 1, 1, 9, 30, tzinfo=UTC)
    assert items[0].published_at.tzinfo is not None


def test_parse_rss_missing_pubdate_is_none():
    items = parse_rss(_rss(_item("t", LINK, None, None)))
    assert items[0].published_at is None


def test_parse_rss_invalid_pubdate_is_none():
    items = parse_rss(_rss(_item("t", LINK, None, "not a date")))
    assert items[0].published_at is None


def test_parse_rss_drops_items_without_title_or_link():
    items = parse_rss(
        _rss(
            _item(None, LINK, None, PUB),
            _item("t", None, None, PUB),
            _item("  ", LINK, None, PUB),
            _item("ok", LINK, None, PUB),
        )
    )
    assert [i.title for i in items] == ["ok"]


def test_build_query_appends_when():
    assert build_query("코스피", "1d") == "코스피 when:1d"


def test_build_query_without_when_is_keyword_only():
    assert build_query("코스피", "") == "코스피"


async def test_fetch_rss_sends_query_and_locale_params():
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=_rss(_item("t", LINK, None, PUB)))

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        items = await fetch_rss(http, "코스피", when="1d")

    assert len(items) == 1
    params = seen[0].url.params
    assert str(seen[0].url).startswith(RSS_SEARCH_URL)
    assert params["q"] == "코스피 when:1d"
    assert (params["hl"], params["gl"], params["ceid"]) == ("ko", "KR", "KR:ko")


@pytest.mark.parametrize("status", [404, 429, 500])
async def test_fetch_rss_raises_on_non_2xx(status: int):
    transport = httpx.MockTransport(lambda r: httpx.Response(status))
    async with httpx.AsyncClient(transport=transport) as http:
        with pytest.raises(httpx.HTTPStatusError):
            await fetch_rss(http, "코스피", when="1d")
