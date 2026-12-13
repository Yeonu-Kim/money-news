from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_KEYWORDS = [
    "증권",
    "주식",
    "코스피",
    "코스닥",
    "증시",
    "공모주",
    "상장",
    "배당",
    "실적 발표",
    "외국인 순매수",
    "기관 순매수",
    "금리",
    "환율",
    "ETF",
    "반도체주",
    "2차전지",
]

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # 필수: DB(money_news). 비밀값이라 기본값을 두지 않는다(ADR 0005). 빠지거나 비면 기동 실패.
    DATABASE_URL: str = Field(min_length=1)

    # 주기 · 한 회차 상한. 타임아웃은 주기보다 짧게 둬서 회차가 겹치지 않게 한다.
    CRAWL_INTERVAL_SECONDS: float = 3600.0
    CRAWL_TIMEOUT_SECONDS: float = 3000.0

    # Google News RSS 검색어. 각 키워드에 `when:<CRAWL_RSS_WHEN>` 을 붙여 최근 기사만 받는다.
    CRAWL_KEYWORDS: list[str] = DEFAULT_KEYWORDS
    CRAWL_RSS_WHEN: str = "1d"

    # 외부 요청 예절: 언론사 본문 동시 요청 수, Google 디코딩 요청 간격(429 회피).
    CRAWL_FETCH_CONCURRENCY: int = 5
    CRAWL_HTTP_TIMEOUT_SECONDS: float = 10.0
    CRAWL_DECODE_DELAY_SECONDS: float = 1.0
    CRAWL_USER_AGENT: str = DEFAULT_USER_AGENT

    # 이보다 짧은 본문은 추출 실패로 보고 저장하지 않는다(페이월 · 차단 페이지 거르기).
    CRAWL_MIN_CONTENT_LENGTH: int = 200


@lru_cache
def get_settings() -> Settings:
    return Settings()
