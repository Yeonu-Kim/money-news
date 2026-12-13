# news-crawler 아키텍처

> 상태: **초안** — 확정되는 결정은 ADR로 고정한다.
> 작성일: 2026-12-13 · 상위 문서: [overview.md](overview.md)

## 1. 역할

증권 · 주식 뉴스를 최대한 많이 모으는 **수집 워커**다. 사용자 요청을 받지 않고 HTTP 포트도 없다.
수집 결과는 `news` 에 `status=rawed` 로 넣는 것으로 끝난다. 요약 · 분류(LLM)와 노출은 app-server · llm-server 의 일이다.

분리 이유: 크롤링은 외부 사이트에 수백 건씩 요청하고 HTML 파싱으로 CPU 를 쓴다. 이것을 사용자 요청 경로(app-server)와 다른 프로세스 · 컨테이너로 떼어 지연과 장애 전파를 막는다.

## 2. 스택

asyncio · httpx · trafilatura(본문 추출) · SQLAlchemy 2.0 async(Core) · asyncpg · pydantic-settings · uv · ruff · pytest(-asyncio)

## 3. 디렉터리 구조

```
app/
  main.py                # python -m app.main [--once], SIGTERM/SIGINT 처리
  core/
    config.py            # Settings (DATABASE_URL, CRAWL_*)
    database.py          # engine / SessionLocal
    signals.py           # app-server 복사본
  modules/crawl/
    google_rss.py        # RSS 검색 요청 · 파싱
    google_decoder.py    # Google 링크 → 언론사 URL
    extractor.py         # 언론사 페이지 → 본문
    urls.py              # URL 정규화 · 해시
    repository.py        # news Table 미러, SELECT · INSERT
    service.py           # crawl_once (한 회차)
    worker.py            # SignalConsumer + SignalTicker
```

## 4. 한 회차 흐름 (`crawl_once`)

```mermaid
flowchart TD
  K[CRAWL_KEYWORDS] -->|키워드마다| R[Google News RSS<br/>q=키워드 when:1d, ko/KR]
  R --> M[Google 링크 기준으로 합침]
  M --> O{original_url 이미 있음?}
  O -->|예| S1[건너뜀]
  O -->|아니오| D[Google 링크 디코딩<br/>순차 + 간격]
  D -->|실패| S2[건너뜀, 다음 회차 재시도]
  D --> N[URL 정규화 → sha256]
  N --> H{url_hash 이미 있음?}
  H -->|예| S3[건너뜀]
  H -->|아니오| E[본문 추출<br/>동시 요청 제한]
  E -->|실패 · 너무 짧음| S4[저장 안 함, 다음 회차 재시도]
  E --> I[INSERT status=rawed<br/>ON CONFLICT url_hash DO NOTHING<br/>항목마다 commit]
```

- **RSS**: `https://news.google.com/rss/search?q=<키워드> when:1d&hl=ko&gl=KR&ceid=KR:ko`. 키워드당 최대 100건. `when:1d` 로 최근 기사만 받아 회차당 양을 제한한다.
- **디코딩**: RSS 링크는 HTTP 리다이렉트가 아니라 JS 로 이동하는 페이지다. 기사 페이지의 `data-n-a-sg`(서명) · `data-n-a-ts`(시각)를 읽어 `batchexecute`(`Fbv4je` / `garturlreq`)로 원문 URL 을 받는다. **비공식 방식**이라 바뀌면 전부 실패한다 → 회차 로그에 `decode_failed` 가 찍히고, 후보 전부가 실패하면 ERROR 로그를 남긴다.
- **본문**: trafilatura 가 HTML bytes 에서 인코딩(EUC-KR 등)을 판별해 본문만 뽑는다. `CRAWL_MIN_CONTENT_LENGTH` 미만이면 페이월 · 차단 페이지로 보고 버린다.
- **중복 방지**: 1차 `original_url`(디코딩 비용 절약), 2차 `url_hash`(같은 기사의 다른 Google 링크 · 표기 차이), 최종 `UNIQUE(url_hash)` + `ON CONFLICT DO NOTHING`(동시 실행 대비).
- **실패 격리**: 키워드 · 항목 단위로 예외를 잡고 계속 간다. 항목마다 commit 하므로 회차가 타임아웃으로 끊겨도 그때까지 넣은 것은 남는다.

## 5. 주기 실행

`crawl_signal` 하나에 consumer 하나, ticker 하나(app-server 와 같은 signal/consumer/trigger 패턴).

- 기동 직후 1회, 이후 `CRAWL_INTERVAL_SECONDS`(기본 3600) 마다.
- 한 회차 상한 `CRAWL_TIMEOUT_SECONDS`(기본 3000). 주기보다 짧게 둬 회차가 겹치지 않는다.
- `--once` 는 consumer 없이 `crawl_once` 를 한 번 돌리고 끝난다.

## 6. 데이터 소유권

- `news` 의 주인은 app-server 다(모델 · Alembic). 이 섹터는 INSERT(`rawed`) · SELECT 만 한다. 상세: [db.md](db.md)
- 새 뉴스를 app-server 에 알리는 깨우기는 아직 없다. LLM 작업 등록(dispatch)은 app-server 가 `rawed` 행을 주기적으로 찾아 처리하는 방식으로 붙일 예정이다(미정).

## 7. 설정

`Settings`(환경변수 > `news-crawler/.env`). 템플릿 `news-crawler/.env.example`.

| 이름                         | 기본값                       | 설명                                 |
| ---------------------------- | ---------------------------- | ------------------------------------ |
| `DATABASE_URL`               | (필수)                       | `money_news`. 비밀값이라 기본값 없음 |
| `CRAWL_INTERVAL_SECONDS`     | 3600                         | 수집 주기                            |
| `CRAWL_TIMEOUT_SECONDS`      | 3000                         | 한 회차 상한                         |
| `CRAWL_KEYWORDS`             | 증권 · 주식 · 코스피 등 16개 | JSON 배열로 덮어쓴다                 |
| `CRAWL_RSS_WHEN`             | `1d`                         | RSS 검색 기간                        |
| `CRAWL_FETCH_CONCURRENCY`    | 5                            | 언론사 본문 동시 요청 수             |
| `CRAWL_HTTP_TIMEOUT_SECONDS` | 10                           | 요청 타임아웃                        |
| `CRAWL_DECODE_DELAY_SECONDS` | 1.0                          | Google 디코딩 요청 간격              |
| `CRAWL_MIN_CONTENT_LENGTH`   | 200                          | 이보다 짧은 본문은 실패로 봄         |
| `CRAWL_USER_AGENT`           | 데스크톱 Chrome UA           |                                      |

## 8. 한계

- 언론사 약관 · robots.txt 준수 여부는 확인하지 않는다. 운영 전에 정책을 정해야 한다.
- 컨테이너를 여러 개 띄우면 각자 같은 요청을 보낸다(저장 중복은 UNIQUE 가 막는다). 한 개만 띄운다.
