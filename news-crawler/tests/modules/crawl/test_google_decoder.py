from urllib.parse import parse_qs

import httpx

from app.modules.crawl.google_decoder import (
    BATCH_EXECUTE_URL,
    decode_google_news_url,
    extract_article_id,
    parse_batch_response,
    parse_decoding_params,
)

ARTICLE_ID = "CBMiabc123_-XYZ"
SIGNATURE = "AZ5sig-value"
TIMESTAMP = "1700000000"
PUBLISHER_URL = "https://www.example.com/a/1"
GOOGLE_LINK = f"https://news.google.com/rss/articles/{ARTICLE_ID}?oc=5"
ARTICLE_HTML = (
    f'<html><c-wiz><div data-n-a-sg="{SIGNATURE}" data-n-a-ts="{TIMESTAMP}"></div></html>'
)
BATCH_BODY = (
    ")]}'\n\n"
    '[["wrb.fr","Fbv4je","[\\"garturlres\\",\\"' + PUBLISHER_URL + '\\",1]",'
    'null,null,null,"generic"],["di",42],["af.httprm",41,"-1",1]]\n\n'
    '25\n[["e",4,null,null,123]]'
)


def test_extract_article_id_from_rss_articles_path():
    assert extract_article_id(GOOGLE_LINK) == ARTICLE_ID


def test_extract_article_id_from_articles_path():
    assert extract_article_id(f"https://news.google.com/articles/{ARTICLE_ID}") == ARTICLE_ID


def test_extract_article_id_is_none_for_other_host():
    assert extract_article_id(f"https://example.com/rss/articles/{ARTICLE_ID}") is None


def test_extract_article_id_is_none_without_article_path():
    assert extract_article_id("https://news.google.com/topics/abc") is None


def test_parse_decoding_params_reads_signature_and_timestamp():
    assert parse_decoding_params(ARTICLE_HTML) == (SIGNATURE, TIMESTAMP)


def test_parse_decoding_params_none_when_missing():
    assert parse_decoding_params('<div data-n-a-sg="x"></div>') is None
    assert parse_decoding_params("<html></html>") is None


def test_parse_batch_response_returns_publisher_url():
    assert parse_batch_response(BATCH_BODY) == PUBLISHER_URL


def test_parse_batch_response_garbage_is_none():
    assert parse_batch_response("garbage") is None
    assert parse_batch_response(")]}'\n\nnot json\n\n") is None
    assert parse_batch_response("") is None


def test_parse_batch_response_rejects_non_http_url():
    body = ")]}'\n\n" + '[["wrb.fr","Fbv4je","[\\"garturlres\\",\\"javascript:x\\",1]"]]\n\n'
    assert parse_batch_response(body) is None


class _Recorder:
    def __init__(
        self,
        *,
        article_html: str = ARTICLE_HTML,
        batch_status: int = 200,
        batch_body: str = BATCH_BODY,
        require_locale: bool = False,
    ) -> None:
        self.article_html = article_html
        self.batch_status = batch_status
        self.batch_body = batch_body
        self.require_locale = require_locale
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if request.method == "POST":
            return httpx.Response(self.batch_status, text=self.batch_body)
        if self.require_locale and "hl" not in request.url.params:
            location = str(request.url.copy_merge_params({"hl": "ko", "gl": "KR"}))
            return httpx.Response(302, headers={"Location": location})
        return httpx.Response(200, text=self.article_html)


async def _decode(handler: _Recorder, link: str = GOOGLE_LINK) -> str | None:
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        return await decode_google_news_url(http, link)


async def test_decode_returns_non_google_link_unchanged():
    handler = _Recorder()
    assert await _decode(handler, "https://www.example.com/x") == "https://www.example.com/x"
    assert handler.requests == []


async def test_decode_returns_none_for_google_link_without_article_id():
    handler = _Recorder()
    assert await _decode(handler, "https://news.google.com/topics/abc") is None
    assert handler.requests == []


async def test_decode_fetches_page_with_locale_then_posts_batch():
    handler = _Recorder(require_locale=True)

    assert await _decode(handler) == PUBLISHER_URL

    page, post = handler.requests[0], handler.requests[-1]
    assert page.method == "GET"
    assert page.url.path.endswith(f"/articles/{ARTICLE_ID}")
    assert dict(page.url.params) == {"hl": "ko", "gl": "KR", "ceid": "KR:ko"}
    assert post.method == "POST"
    assert str(post.url) == BATCH_EXECUTE_URL
    freq = parse_qs(post.content.decode())["f.req"][0]
    assert ARTICLE_ID in freq
    assert SIGNATURE in freq
    assert TIMESTAMP in freq


async def test_decode_follows_302_that_adds_locale_params():
    # 파라미터를 붙인 채 요청하지 않는 클라이언트라면 302 를 따라가야 한다.
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            return httpx.Response(200, text=BATCH_BODY)
        if request.url.path == f"/articles/{ARTICLE_ID}" and not request.url.params:
            return httpx.Response(302, headers={"Location": f"/articles/{ARTICLE_ID}?hl=ko"})
        return httpx.Response(200, text=ARTICLE_HTML)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        assert await decode_google_news_url(http, GOOGLE_LINK) == PUBLISHER_URL


async def test_decode_returns_none_when_params_missing():
    handler = _Recorder(article_html="<html>no params</html>")
    assert await _decode(handler) is None
    assert all(r.method == "GET" for r in handler.requests)


async def test_decode_falls_back_to_rss_articles_path():
    paths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            return httpx.Response(200, text=BATCH_BODY)
        paths.append(request.url.path)
        if request.url.path.startswith("/rss/"):
            return httpx.Response(200, text=ARTICLE_HTML)
        return httpx.Response(404)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        assert await decode_google_news_url(http, GOOGLE_LINK) == PUBLISHER_URL
    assert paths == [f"/articles/{ARTICLE_ID}", f"/rss/articles/{ARTICLE_ID}"]


async def test_decode_returns_none_on_batch_http_error():
    assert await _decode(_Recorder(batch_status=429)) is None


async def test_decode_returns_none_on_connection_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom", request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        assert await decode_google_news_url(http, GOOGLE_LINK) is None


async def test_decode_returns_none_on_unparsable_response():
    assert await _decode(_Recorder(batch_body="<html>captcha</html>")) is None
