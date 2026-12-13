# money-news

증권 뉴스를 수집해 LLM으로 요약·분류하고, 사용자 행동에 따라 추천 상세 카테고리를 바꿔 보여 주는 서비스.
섹터 5개(client · app-server · llm-server · news-crawler · db)로 된 모노레포다.

## 디렉터리 지도

| 경로          | 역할                                                  | 스택                                      | 섹터 규칙                                    |
| ------------- | ----------------------------------------------------- | ----------------------------------------- | -------------------------------------------- |
| `client/`     | 웹 프론트엔드                                         | React 19 · Vite 8 · TypeScript 7 · oxlint | [client/CLAUDE.md](client/CLAUDE.md)         |
| `app-server/` | 앱 API (뉴스 · 사용자 행동 · 추천). 앱 테이블의 주인  | FastAPI · SQLAlchemy async · uv · ruff    | [app-server/CLAUDE.md](app-server/CLAUDE.md) |
| `llm-server/` | LLM 작업 처리 (요약 · 분류). `llm_jobs` 테이블의 주인 | FastAPI · SQLAlchemy async · uv · ruff    | [llm-server/CLAUDE.md](llm-server/CLAUDE.md) |
| `news-crawler/` | 뉴스 수집 워커 (Google News RSS → 본문). `news` 에 INSERT 만 | asyncio · httpx · trafilatura · uv · ruff | [news-crawler/CLAUDE.md](news-crawler/CLAUDE.md) |
| `db/`         | Postgres 초기화 스크립트 (`initdb/`)                  | Postgres 16                               | [db/CLAUDE.md](db/CLAUDE.md)                 |
| `docs/`       | 아키텍처 문서 · ADR                                   | Markdown                                  | —                                            |

섹터 디렉터리에서 작업하면 그 섹터의 `CLAUDE.md`가 함께 로드된다. 섹터 규칙이 이 파일보다 구체적이면 섹터 규칙을 따른다.

## 섹터 경계 (어기지 말 것)

- **섹터끼리 코드를 import 하지 않는다.** app-server ↔ llm-server는 각자 `app/` 패키지를 갖는다. 공통 코드처럼 보여도 복사해서 각자 소유한다 (`core/signals.py`, `core/wake.py` 가 그 예).
- **DB 는 하나(`money_news`)를 두 서버가 함께 쓴다. 소유권은 테이블 · 컬럼 단위다.**
  - `llm_jobs` 를 뺀 앱 테이블(뉴스 · 사용자 · 행동 로그 · 추천)은 app-server 가 주인이다. llm-server 는 접근하지 않는다.
  - `llm_jobs` 는 llm-server 가 주인이다. app-server 는 **INSERT** 하고 `sinked_at` · `apply_attempts` **만** 갱신한다.
  - `llm_jobs.status` 등 나머지 컬럼은 llm-server 만 바꾼다.
  - news-crawler 는 `news` 에 **INSERT(`status=rawed`)** 와 중복 검사용 **SELECT** 만 한다. UPDATE · DELETE · 다른 테이블 접근은 하지 않는다.
- **스키마 · 마이그레이션은 app-server Alembic 하나가 전부 소유한다**(`llm_jobs` 포함). 다른 섹터는 테이블을 만들거나 바꾸지 않는다.
- **서버 간 호출은 "깨우기"뿐이다.** `POST /internal/wake`(llm-server), `POST /internal/llm/wake`(app-server), 헤더 `X-Internal-Key`. 데이터는 HTTP로 주고받지 않고 작업 테이블로 주고받는다. 깨우기가 실패해도 3초 ticker 가 줍는다.
- client 는 app-server 만 호출한다(`/api` 프록시). llm-server 를 직접 부르지 않는다.

자세한 근거: [docs/architecture/overview.md](docs/architecture/overview.md), [docs/async_llm_jobs.md](docs/async_llm_jobs.md)

## 명령어

```bash
# 전체 스택 (README.md 참고)
cp .env.example .env                                # compose 변수
cp app-server/.env.example app-server/.env          # 서버별 설정 (INTERNAL_API_KEY 는 두 서버 동일)
cp llm-server/.env.example llm-server/.env
cp news-crawler/.env.example news-crawler/.env
docker compose up --build
docker compose up -d db                            # DB 만 띄우고 서버는 로컬로

# 파이썬 서버 (app-server / llm-server 각 디렉터리에서)
uv sync
uv run ruff format . && uv run ruff check .
uv run pytest
uv run uvicorn app.main:app --reload --port 8000   # llm-server 는 8001
uv run alembic upgrade head                        # app-server 에서만. 사용자 요청 시에만 실행

# news-crawler (HTTP 없는 워커)
uv sync && uv run ruff format . && uv run ruff check . && uv run pytest
uv run python -m app.main --once                   # 한 회차만 수집

# client
npm install
npm run lint && npm run build
npm run dev
```

## 작업 흐름

1. **이해** — 해당 섹터의 `CLAUDE.md` 와 `docs/architecture/<섹터>.md` 를 먼저 읽는다. 관련 ADR(`docs/adr/`)이 있으면 확인한다.
2. **모호하면 묻는다** — 엣지 케이스 · 소유권 · 상태 전이가 정해지지 않았으면 구현 전에 사용자에게 묻는다.
3. **구현** — 섹터 아키텍처의 레이어 · 의존 방향을 지킨다.
4. **테스트** — 파이썬 섹터(app-server · llm-server · news-crawler) 변경이면 `test-writer` 서브에이전트에게 테스트 작성/보강을 맡긴다.
5. **검증** — 섹터별 lint · test · build 를 돌리고 결과를 그대로 보고한다. 실패를 숨기지 않는다.
6. **기록** — 사소하지 않은 변경이면 `adr-writer` 서브에이전트를 호출해 ADR을 남긴다. task 이름, 무엇을 왜 바꿨는지, 바꾼 파일, 검증 결과를 넘겨준다. ADR 은 task 단위이고, 같은 task 를 이어서 작업하면 기존 ADR 아래에 날짜별 기록이 덧붙는다.
7. **커밋** — 사용자가 요청하면 `split-commits` 스킬로 논리 단위 커밋을 만든다. push 는 하지 않는다.

변경 내용을 사람에게 설명할 때는 `explain-diff` 스킬을 쓴다.

## 문서

- 아키텍처(섹터별, 초안): `docs/architecture/{overview,client,app-server,llm-server,news-crawler,db}.md`
- LLM 작업 프로토콜: `docs/async_llm_jobs.md`
- ADR: `docs/adr/` (템플릿 `0000-template.md`, 인덱스 `README.md`)

아키텍처 문서와 코드가 어긋나면 코드를 문서에 억지로 맞추지 말고 사용자에게 알린다. 결정이 바뀌면 문서를 고치고 ADR을 남긴다.

## 금지

- 섹터 간 import, 다른 섹터 DB 테이블 무단 쓰기 금지 (위 "섹터 경계").
- `client/dist/`, lock 파일을 손으로 고치지 않는다.
- 사용자가 요청하지 않은 push · 배포 · 마이그레이션 실행 금지.
- 문서 · 주석 · 커밋 메시지는 한국어로 쓴다. 식별자는 영어.
