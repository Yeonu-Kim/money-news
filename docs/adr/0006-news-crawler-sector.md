# 0006. 뉴스 크롤러 섹터 (Google News RSS)

- 종류: 추가

---

## 2026-12-13 — `news-crawler/` 섹터와 `news` 테이블 추가

사용자 요청: 키워드 기반 Google News RSS 로 증권·주식 뉴스를 최대한 많이 모으고, 기사 페이지에서 본문을 받아 1시간마다 `news` 테이블에 저장한다.
처음 계획은 app-server 모듈이었으나 사용자가 별도 섹터 + 별도 docker 서비스로 요청해 `news-crawler/` 로 분리했다.

사용자 결정:

- 크롤러는 포트 없는 asyncio 워커. `python -m app.main` 은 시작 시 1회 실행 후 `CRAWL_INTERVAL_SECONDS`(3600)마다 반복하고, `--once` 는 1회만 실행한다.
- `news` 테이블은 app-server 소유(모델 + Alembic). news-crawler 는 INSERT(`status=rawed`, `ON CONFLICT (url_hash) DO NOTHING`)와 중복 확인용 SELECT 만 하며, 쓰는 컬럼의 Core Table 사본을 따로 둔다.
- `url` = 정규화한 언론사 URL, `original_url` = Google News RSS 링크, `url_hash` = sha256(url) UNIQUE.
- 본문 추출에 실패하면 저장하지 않는다(RSS 에 남아 있으면 다음 회차에 재시도). 그래서 `content` 는 NOT NULL.
- 컬럼: id, title, press, url, url_hash, original_url, content, published_at(기사작성일), created_at, updated_at, status(rawed/unreviewed/reviewed, 초기값 rawed).

구현 요점:

- RSS 검색: `q=<kw> when:1d&hl=ko&gl=KR&ceid=KR:ko`. 기본 키워드 16개, `CRAWL_KEYWORDS` 로 변경 가능.
- Google 링크는 HTTP 리다이렉트가 아니다. decoder 가 기사 페이지를 GET(locale 파라미터 + `follow_redirects`)해 `data-n-a-sg`/`data-n-a-ts` 를 읽고 batchexecute(`Fbv4je`/`garturlreq`)로 POST 한다. 라이브 스모크 테스트에서 Google 이 hl/gl/ceid 를 붙이는 302 를 내서 처음엔 디코드가 전부 실패했고, 이 처리로 해결했다.
- 비공식 경로라 실패 시 None 반환 + 로그, 전부 실패하면 ERROR 로그.
- 본문: trafilatura(EUC-KR 처리)를 `asyncio.to_thread` 로 실행, 최소 200자.
- URL 정규화: scheme/host 소문자, fragment 제거, `utm_*`/`fbclid`/`gclid`/`dclid`/`igshid`/`mc_*` 제거, query 정렬, 기본 포트 제거.
- 중복 방지: original_url 사전 조회, url_hash 조회, 회차 내 seen set, UNIQUE 제약.
- 디코드는 순차(`CRAWL_DECODE_DELAY_SECONDS` 간격), 본문 수집은 `CRAWL_FETCH_CONCURRENCY` Semaphore + TaskGroup(타임아웃 시 함께 취소), 건별 commit.
- app-server 에서 복사한 `SignalConsumer`/`SignalTicker`(`core/signals.py`) 사용. `CRAWL_TIMEOUT_SECONDS`=3000 (< 주기).
- `DATABASE_URL` 은 `Field(min_length=1)`, 기본값 없음, `.env.example` 은 빈 값 (ADR 0005 규칙).
- app-server: `app/core/database.py` 에 naming convention 을 가진 `Base(DeclarativeBase)` 추가, `app/modules/news/models.py`(News, NewsStatus; status 는 VARCHAR(20)+CHECK 비네이티브 enum; 인덱스 status, original_url, published_at DESC). Alembic 초기화(`alembic.ini` file_template `%(rev)s_%(slug)s` — 사용자 요청으로 날짜 접두어 제거, revision id 는 `--rev-id` 로 4자리 연번), 리비전 `0001_create_news.py`. 마이그레이션은 실행하지 않았다.

변경 파일:

- `news-crawler/**` — 추가: pyproject.toml, uv.lock(생성), Dockerfile, .dockerignore, .env.example, CLAUDE.md, `app/core/{config,database,signals}.py`, `app/main.py`, `app/modules/crawl/{google_rss,google_decoder,extractor,urls,repository,service,worker}.py`, tests
- `app-server/app/core/database.py` — 수정: `Base` 추가
- `app-server/app/modules/news/{__init__,models}.py` — 추가: News 모델
- `app-server/alembic.ini`, `app-server/alembic/{env.py,script.py.mako,versions/0001_create_news.py}` — 추가
- `app-server/tests/modules/news/test_models.py` — 추가
- `app-server/CLAUDE.md` — 수정
- `docker-compose.yml` — 수정: `news-crawler` 서비스
- `.github/workflows/ci.yml` — 수정: 매트릭스에 news-crawler
- `CLAUDE.md`, `README.md` — 수정: 섹터 지도, 경계 규칙, 명령어
- `docs/architecture/news-crawler.md` — 추가; `overview.md`, `db.md`, `app-server.md` — 수정
- `.claude/agents/test-writer.md`, `.claude/skills/split-commits/SKILL.md` — 수정: 섹터 목록에 news-crawler
- 검증: news-crawler `uv run --locked ruff format --check . && ruff check . && pytest -q` — 85 passed (urllib3 PySocks 경고 1)
- 검증: app-server 같은 명령 — 30 passed
- 검증: 라이브 스모크(DB 없음) — RSS "코스피" 100건, 6/6 언론사 URL 디코드(hankyung, sisajournal-e, ytn, khan, seoul, mt), 본문 1239~2887자 추출
- 검증: `alembic upgrade head --sql` 로 DDL 렌더링 확인, `alembic history` 가 `<base> -> 0001 (head)`
- 검증: `docker compose config` — 더미 env 파일로 5개 서비스(db, app-server, llm-server, news-crawler, client) 파싱 확인. 로컬 `news-crawler/.env` 가 없어 그대로는 실패. 인자 없는 `docker compose config` 는 HEAD 의 compose 파일에서도 "setenv: invalid argument" 로 실패(기존 로컬 .env 문제, 이번 변경과 무관)
- 미실행: 실제 DB 마이그레이션, 실제 `--once` INSERT 실행 (마이그레이션 실행은 사용자 승인 필요)
- 남은 일: Google 디코드는 비공식이라 깨질 수 있다.
- 남은 일: 언론사 이용약관/robots 는 검토하지 않았다.
- 남은 일: 크롤러 컨테이너를 여러 개 띄우면 요청이 중복된다(UNIQUE 로 행 중복은 막힘).
- 남은 일: 새 rawed 뉴스에 대해 app-server 를 깨우는 호출이 아직 없다(LLM 연동 때 결정).
- 남은 일: 모델 인덱스는 `published_at.desc()`, 마이그레이션은 `sa.text("published_at DESC")` 라 `alembic check` 가 가짜 diff 를 낼 수 있다(DB 없이 미확인).
