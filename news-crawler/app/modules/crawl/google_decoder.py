"""Google News 기사 링크 → 언론사 원문 URL.

RSS 의 링크(news.google.com/rss/articles/<id>)는 HTTP 리다이렉트가 아니라 JS 로 이동하는 페이지다.
그래서 Google 웹이 쓰는 방식을 그대로 따른다:
  1. 기사 페이지를 받아 서명(data-n-a-sg) · 시각(data-n-a-ts)을 읽는다.
  2. batchexecute(Fbv4je · garturlreq)에 POST 해 원문 URL 을 받는다.
공식 API 가 아니므로 언제든 바뀔 수 있다. 실패는 None 으로 돌려주고 호출 쪽이 건너뛴다.
"""

import json
import logging
import re
from urllib.parse import urlsplit

import httpx

logger = logging.getLogger(__name__)

GOOGLE_NEWS_HOST = "news.google.com"
BATCH_EXECUTE_URL = "https://news.google.com/_/DotsSplashUi/data/batchexecute"
ARTICLE_LOCALE = {"hl": "ko", "gl": "KR", "ceid": "KR:ko"}
_ARTICLE_PATH_RE = re.compile(r"/(?:rss/)?(?:articles|read)/([A-Za-z0-9_\-]+)")
_SIGNATURE_RE = re.compile(r'data-n-a-sg="([^"]+)"')
_TIMESTAMP_RE = re.compile(r'data-n-a-ts="(\d+)"')


def extract_article_id(link: str) -> str | None:
    parts = urlsplit(link)
    if parts.hostname != GOOGLE_NEWS_HOST:
        return None
    m = _ARTICLE_PATH_RE.search(parts.path)
    return m.group(1) if m else None


def parse_decoding_params(html: str) -> tuple[str, str] | None:
    sg = _SIGNATURE_RE.search(html)
    ts = _TIMESTAMP_RE.search(html)
    if not sg or not ts:
        return None
    return sg.group(1), ts.group(1)


def build_batch_payload(article_id: str, signature: str, timestamp: str) -> str:
    inner = (
        '["garturlreq",[["X","X",["X","X"],null,null,1,1,"US:en",null,1,null,null,null,null,'
        'null,0,1],"X","X",1,[1,1,1],1,1,null,0,0,null,0],'
        f'"{article_id}",{timestamp},"{signature}"]'
    )
    return json.dumps([[["Fbv4je", inner]]])


def parse_batch_response(text: str) -> str | None:
    """batchexecute 응답에서 원문 URL 을 꺼낸다. 형식: `)]}'\\n\\n<json>\\n\\n...`."""
    try:
        chunk = text.split("\n\n")[1]
        envelope = json.loads(chunk)
        for entry in envelope:
            if isinstance(entry, list) and len(entry) > 2 and entry[0] == "wrb.fr" and entry[2]:
                url = json.loads(entry[2])[1]
                if isinstance(url, str) and url.startswith(("http://", "https://")):
                    return url
    except (IndexError, TypeError, ValueError):
        return None
    return None


async def _fetch_params(http: httpx.AsyncClient, article_id: str) -> tuple[str, str] | None:
    for path in ("articles", "rss/articles"):
        # 로케일 파라미터가 없으면 붙여서 다시 보내라는 302 가 오므로 처음부터 붙이고 따라간다.
        res = await http.get(
            f"https://{GOOGLE_NEWS_HOST}/{path}/{article_id}",
            params=ARTICLE_LOCALE,
            follow_redirects=True,
        )
        if res.status_code == 200:
            params = parse_decoding_params(res.text)
            if params:
                return params
    return None


async def decode_google_news_url(http: httpx.AsyncClient, link: str) -> str | None:
    """Google News 링크면 원문 URL 로 풀고, 이미 다른 호스트면 그대로 돌려준다."""
    if urlsplit(link).hostname != GOOGLE_NEWS_HOST:
        return link
    article_id = extract_article_id(link)
    if article_id is None:
        logger.warning("google link without article id: %s", link)
        return None
    try:
        params = await _fetch_params(http, article_id)
        if params is None:
            logger.warning("decoding params not found: %s", article_id)
            return None
        signature, timestamp = params
        res = await http.post(
            BATCH_EXECUTE_URL,
            data={"f.req": build_batch_payload(article_id, signature, timestamp)},
            headers={"Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"},
        )
        res.raise_for_status()
    except httpx.HTTPError as exc:
        logger.warning("google decode request failed: %s (%s)", article_id, exc)
        return None
    url = parse_batch_response(res.text)
    if url is None:
        logger.warning("google decode response unparsable: %s", article_id)
    return url
