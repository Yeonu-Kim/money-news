import httpx

from app.modules.crawl.extractor import fetch_content

MIN_LENGTH = 200
URL = "https://www.example.com/news/1"

PARAGRAPHS = [
    "코스피 지수가 외국인과 기관의 동반 순매수에 힘입어 사흘 연속 상승하며 장을 마감했다. "
    "반도체 대형주가 지수를 끌어올렸고 거래대금도 전일보다 크게 늘어났다.",
    "시장에서는 미국 연방준비제도의 금리 인하 기대감이 위험자산 선호를 키웠다고 분석한다. "
    "원달러 환율 역시 하락 안정세를 보이며 외국인 수급에 우호적인 환경을 만들었다.",
    "전문가들은 다음 주 발표될 주요 기업의 실적이 추가 상승의 분수령이 될 것으로 내다봤다. "
    "다만 단기 급등에 따른 차익 실현 매물이 나올 수 있어 변동성에 유의해야 한다고 조언했다.",
    "한편 코스닥 지수도 2차전지와 바이오 업종을 중심으로 상승 마감했으며 "
    "개인 투자자는 순매도로 대응했다. 업계는 연말 배당 시즌을 앞두고 수급 변화를 주시하고 있다.",
]


def _html(charset_meta: str = '<meta charset="utf-8">') -> str:
    paras = "".join(f"<p>{p}</p>" for p in PARAGRAPHS)
    return (
        f"<!DOCTYPE html><html lang='ko'><head>{charset_meta}<title>코스피 상승</title></head>"
        "<body><header><nav>메뉴 홈 증권 경제</nav></header>"
        f"<article><h1>코스피 사흘 연속 상승</h1>{paras}</article>"
        "<footer>Copyright 뉴스</footer></body></html>"
    )


async def _fetch(response: httpx.Response | Exception) -> str | None:
    def handler(request: httpx.Request) -> httpx.Response:
        if isinstance(response, Exception):
            raise response
        return response

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        return await fetch_content(http, URL, min_length=MIN_LENGTH)


async def test_fetch_content_returns_korean_article_text():
    res = httpx.Response(200, headers={"content-type": "text/html; charset=utf-8"}, text=_html())
    text = await _fetch(res)
    assert text is not None
    assert "코스피 지수가 외국인과 기관의 동반 순매수" in text
    assert "연말 배당 시즌" in text
    assert len(text) >= MIN_LENGTH


async def test_fetch_content_decodes_euc_kr_page():
    body = _html('<meta charset="euc-kr">').encode("euc-kr")
    res = httpx.Response(200, headers={"content-type": "text/html"}, content=body)
    text = await _fetch(res)
    assert text is not None
    assert "코스피 지수가 외국인과 기관의 동반 순매수" in text
    assert "�" not in text


async def test_fetch_content_none_on_transport_error():
    assert await _fetch(httpx.ConnectError("boom")) is None


async def test_fetch_content_none_on_timeout():
    assert await _fetch(httpx.ReadTimeout("slow")) is None


async def test_fetch_content_none_on_non_200():
    res = httpx.Response(403, headers={"content-type": "text/html"}, text=_html())
    assert await _fetch(res) is None


async def test_fetch_content_none_on_non_html_content_type():
    res = httpx.Response(200, headers={"content-type": "application/pdf"}, content=b"%PDF-1.4")
    assert await _fetch(res) is None


async def test_fetch_content_none_when_text_shorter_than_min_length():
    html = "<html><body><article><p>짧은 본문입니다.</p></article></body></html>"
    res = httpx.Response(200, headers={"content-type": "text/html"}, text=html)
    assert await _fetch(res) is None
