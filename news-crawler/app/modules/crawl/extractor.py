"""언론사 기사 페이지에서 본문 추출"""

import asyncio
import logging

import httpx
import trafilatura

logger = logging.getLogger(__name__)


def extract_text(html: bytes, *, url: str | None = None) -> str | None:
    """HTML(bytes) → 본문. 인코딩(EUC-KR 등) 판별은 trafilatura 가 한다."""
    text = trafilatura.extract(
        html,
        url=url,
        include_comments=False,
        include_tables=False,
        favor_precision=True,
    )
    return text.strip() if text else None


async def fetch_content(http: httpx.AsyncClient, url: str, *, min_length: int) -> str | None:
    """본문을 받아 오면 문자열, 실패(요청 실패 · HTML 아님 · 너무 짧음)면 None."""
    try:
        res = await http.get(url, follow_redirects=True)
    except httpx.HTTPError as exc:
        logger.info("article fetch failed: %s (%s)", url, exc)
        return None
    if res.status_code != 200:
        logger.info("article fetch status %s: %s", res.status_code, url)
        return None
    if "html" not in res.headers.get("content-type", "html").lower():
        return None
    # lxml 파싱은 CPU 작업이라 이벤트 루프를 막지 않게 스레드로 넘긴다.
    text = await asyncio.to_thread(extract_text, res.content, url=str(res.url))
    if text is None or len(text) < min_length:
        logger.info("article content too short: %s", url)
        return None
    return text
