"""Google News RSS 검색 결과 수집."""

import logging
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime
from email.utils import parsedate_to_datetime

import httpx

logger = logging.getLogger(__name__)

RSS_SEARCH_URL = "https://news.google.com/rss/search"
RSS_LOCALE = {"hl": "ko", "gl": "KR", "ceid": "KR:ko"}


@dataclass(frozen=True)
class RssItem:
    title: str  # " - 언론사" 접미사를 뗀 제목
    link: str  # Google News 링크 (news.original_url)
    press: str | None  # <source> 텍스트
    published_at: datetime | None


def _parse_pub_date(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None


def _strip_press_suffix(title: str, press: str | None) -> str:
    if press and title.endswith(f" - {press}"):
        return title[: -len(press) - 3].strip()
    return title.strip()


def parse_rss(xml: bytes) -> list[RssItem]:
    """RSS 본문을 RssItem 목록으로. 제목 · 링크가 없는 항목은 버린다."""
    root = ET.fromstring(xml)
    items: list[RssItem] = []
    for node in root.iter("item"):
        title = (node.findtext("title") or "").strip()
        link = (node.findtext("link") or "").strip()
        if not title or not link:
            continue
        press = (node.findtext("source") or "").strip() or None
        items.append(
            RssItem(
                title=_strip_press_suffix(title, press),
                link=link,
                press=press,
                published_at=_parse_pub_date(node.findtext("pubDate")),
            )
        )
    return items


def build_query(keyword: str, when: str) -> str:
    return f"{keyword} when:{when}" if when else keyword


async def fetch_rss(http: httpx.AsyncClient, keyword: str, *, when: str) -> list[RssItem]:
    res = await http.get(RSS_SEARCH_URL, params={"q": build_query(keyword, when), **RSS_LOCALE})
    res.raise_for_status()
    return parse_rss(res.content)
