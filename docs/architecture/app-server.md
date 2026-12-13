# app-server 아키텍처

> 상태: **초안** — 확정되는 결정은 ADR로 고정한다.
> 작성일: 2026-12-13 · 상위 문서: [overview.md](overview.md)

## 1. 역할

사용자 요청을 받는 유일한 서버. 뉴스 · 사용자 · 행동 로그 · 추천의 정본(앱 테이블)을 소유하고,
LLM 이 필요한 일은 `llm_jobs` 에 등록만 한 뒤 결과를 비동기로 반영한다.
**사용자 요청 경로에서 LLM 을 기다리지 않는다.**

## 2. 스택

FastAPI · pydantic-settings · SQLAlchemy 2.0 async · asyncpg · Alembic · httpx · uv · ruff · pytest(-asyncio)

## 3. 디렉터리 구조

```
alembic/               # DB 전체(llm_jobs 포함) 마이그레이션. 이 서버가 유일한 주인
app/
  main.py              # FastAPI 앱, lifespan(consumer 시작/종료), 라우터 등록
  core/                # 횡단 관심사. modules 를 import 하지 않는다.
    config.py          # Settings, get_settings()
    database.py        # engine/AsyncSessionLocal (llm-server 와 공용 DB, llm_jobs 포함)
    security.py        # require_internal_key
    signals.py         # Signal, SignalConsumer, SignalTicker
    wake.py            # HttpWaker
  modules/
    llm_jobs/          # LLM 작업 dispatch/apply consumer + /internal/llm/wake
    news/              # news 모델(스키마 주인). 조회 API 는 예정. 수집은 news-crawler 섹터
    users/             # (예정) 사용자 · 인증
    activity/          # (예정) 행동 로그
    recommendation/    # (예정) 카테고리 추천
```

## 4. 모듈 내부 레이어

```
router.py      HTTP ↔ schema. 얇게. Depends 로 세션/인증 주입.
schemas.py     pydantic 요청/응답 모델 (API 계약)
service.py     유스케이스. 트랜잭션 경계(commit/rollback)는 여기.
repository.py  SQL/ORM 접근. commit 하지 않는다.
models.py      SQLAlchemy ORM 모델 (앱 테이블)
```

요청 흐름: `router → schema 검증 → service → repository → models`.
작은 모듈은 service/repository 를 합쳐도 되지만, 라우터에 SQL 을 쓰지 않는다는 규칙은 유지한다.

## 5. 의존 방향

- `modules/* → core` 허용, `core → modules` 금지.
- `modules/a ↛ modules/b`. 다른 모듈의 데이터가 필요하면:
  1. 정말 같은 이유로 바뀌는 것인지 보고 모듈 경계를 재검토하거나,
  2. 상대 모듈 service 의 공개 함수만 호출하도록 ADR 로 예외를 기록한다.
- `llm-server` 코드 import 금지(별도 섹터).

## 6. LLM 작업 연동 (`modules/llm_jobs`)

| consumer | signal            | 트리거                            | 하는 일                                                                                                                                             |
| -------- | ----------------- | --------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------- |
| dispatch | `dispatch_signal` | ticker, 앱 API 핸들러             | 앱 테이블에서 미등록 요청을 찾아 `llm_jobs` INSERT → 커밋 뒤 llm-server 깨우기                                                                      |
| apply    | `apply_signal`    | ticker, `POST /internal/llm/wake` | `status IN (done, dead) AND sinked_at IS NULL` 를 SKIP LOCKED 로 잡아 앱 테이블 반영 + `sinked_at` 기록(한 트랜잭션). 실패 시 `apply_attempts += 1` |

- 같은 DB 이므로 반영과 `sinked_at` 기록을 한 트랜잭션으로 묶는다. 그래도 **반영은 멱등하게** 둔다(재시도 · 수동 재처리 대비).
- 상세: [../async_llm_jobs.md](../async_llm_jobs.md)

## 7. 설정

모든 설정은 `Settings`(환경변수 > `app-server/.env`)로. 템플릿은 `app-server/.env.example`.

- 필수(기본값 없음, 빠지면 기동 실패): `DATABASE_URL`(llm-server 와 같은 DB), `INTERNAL_API_KEY`(llm-server 와 같은 값).
- 선택: `LLM_SERVER_URL`, `LLM_CONSUMER_*`, `CORS_ORIGINS`.
- compose 는 `app-server/.env` 를 `env_file` 로 읽고 DB · 상대 서버 URL 만 `environment` 로 덮어쓴다.

## 8. 테스트

- `tests/` 에 pytest-asyncio. 시간에 의존하는 코드(`SignalConsumer`, `SignalTicker`)는 `clock`/`sleep` 주입으로 테스트.
- 외부 HTTP 는 `httpx.MockTransport`. DB 테스트는 (예정) 테스트용 Postgres + 트랜잭션 롤백.

## 9. 새 모듈 추가 절차

1. `app/modules/<context>/` 생성, 필요한 레이어 파일 작성.
2. ORM 모델 추가 시 Alembic 리비전 생성.
3. `app/main.py` 에 라우터 등록, 백그라운드 작업이면 lifespan 에 consumer 추가.
4. 이 문서 §3 갱신, ADR 작성.
