# Money News

증권 뉴스를 수집하고, 사용자 행동에 따라 추천하는 상세 카테고리를 바꿔 보여 주는 서비스.

## 구성

| 디렉터리      | 역할                                     | 스택                       | 포트 |
| ------------- | ---------------------------------------- | -------------------------- | ---- |
| `client/`     | 웹 클라이언트                            | React + Vite + TypeScript  | 5173 |
| `app-server/` | 뉴스 · 사용자 행동 · 카테고리 추천 API   | FastAPI, SQLAlchemy(async) | 8000 |
| `llm-server/` | LLM 호출(요약 · 분류 등) 작업 처리       | FastAPI, SQLAlchemy(async) | 8001 |
| `news-crawler/` | 뉴스 수집 워커(Google News RSS, 1시간 주기) | asyncio, httpx, trafilatura | —  |
| `db/`         | Postgres 16 (`money_news`, 공용)         | postgres:16-alpine         | 5432 |

app-server 와 llm-server 는 공유 작업 테이블 + HTTP 깨우기 + 3초 폴링으로 비동기 연동한다.
자세한 설계는 [docs/async_llm_jobs.md](docs/async_llm_jobs.md).

## 실행

```bash
cp .env.example .env                          # compose 변수 (POSTGRES_*)
cp app-server/.env.example app-server/.env    # 서버별 설정
cp llm-server/.env.example llm-server/.env
cp news-crawler/.env.example news-crawler/.env
docker compose up --build
docker compose exec app-server alembic upgrade head   # 테이블 생성(처음 한 번, 스키마가 바뀔 때마다)
```

- 클라이언트: http://localhost:5173 (`/api/*` 는 app-server 로 프록시)
- app-server: http://localhost:8000/docs
- llm-server: http://localhost:8001/docs

소스는 바인드 마운트라 코드 수정이 바로 반영된다(uvicorn `--reload`, Vite HMR).
`pyproject.toml` / `package.json` 을 바꾸면 `docker compose up --build` 로 이미지를 다시 만든다.

DB 초기화 스크립트(`db/initdb/`)는 볼륨이 비어 있을 때만 돈다. 다시 돌리려면 `docker compose down -v`.

## 컨테이너 없이 개발

```bash
docker compose up -d db                         # DB 만 컨테이너로
# 서버별 .env 는 위에서 만든 것을 그대로 쓴다(localhost 기준)

cd app-server && uv sync && uv run uvicorn app.main:app --reload --port 8000
cd llm-server && uv sync && uv run uvicorn app.main:app --reload --port 8001
cd app-server && uv run alembic upgrade head      # 테이블 생성
cd news-crawler && uv sync && uv run python -m app.main          # 워커 (--once: 한 회차만)
cd client && npm install && npm run dev
```
