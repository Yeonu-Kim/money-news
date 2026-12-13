# 비동기 LLM 작업 프로토콜 (`llm_jobs`)

> 상태: **초안** — 코드 주석(`app-server/app/modules/llm_jobs/consumers.py`, `llm-server/app/modules/jobs/supervisor.py`)을 정리한 문서.
> 스키마 · 상태 머신: [architecture/db.md](architecture/db.md)

## 1. 원칙

- **데이터는 테이블로, 신호는 HTTP로.** 두 서버는 `llm_jobs` 행으로만 데이터를 주고받는다. HTTP 는 "지금 테이블을 보라"는 깨우기뿐이다.
- **깨우기는 최적화.** 실패해도 양쪽 ticker(`LLM_POLL_INTERVAL_SECONDS`, 기본 3초)가 signal 을 켜므로 결과는 늦을 뿐 유실되지 않는다.
- **커밋 뒤에 깨운다.** 깨운 쪽이 아직 안 보이는 행을 찾는 일이 없도록.
- **상태 변경 주체는 하나.** `status` 와 그 관련 컬럼은 llm-server 만, `sinked_at` · `apply_attempts` 는 app-server 만 쓴다.

## 2. 흐름

```mermaid
sequenceDiagram
  participant A as app-server
  participant DB as money_news (llm_jobs)
  participant L as llm-server
  A->>DB: INSERT (pending) [commit]
  A-->>L: POST /internal/wake
  L->>DB: claim: SKIP LOCKED → in_progress, lease_token [commit]
  L->>L: LLM 호출 (트랜잭션 밖)
  L->>DB: done / failed / dead WHERE lease_token=:tok [commit]
  L-->>A: POST /internal/llm/wake
  A->>DB: done|dead AND sinked_at IS NULL, SKIP LOCKED
  A->>DB: 앱 테이블 반영 (멱등) + sinked_at = now() [같은 트랜잭션, commit]
```

## 3. 단계별 규칙

### 등록 (app-server, `dispatch_once`)

1. 앱 테이블에서 아직 등록 안 된 요청을 찾는다(정본은 앱 테이블). 원본 저장과 같은 트랜잭션에서 INSERT 해도 된다.
2. `llm_jobs` 에 INSERT(`status=pending`). 중복 등록 방지는 `(kind, ref_id)` 유니크로.
3. 넣은 게 있으면 커밋 후 `waker.wake()`.

### 처리 (llm-server, `supervise_once`)

1. **timeout 회수**: `in_progress` 이고 `started_at + LLM_JOB_TIMEOUT_MINUTES` 경과 → `failed`(상한이면 `dead`), `lease_token = NULL`.
2. **claim**: `pending` 또는 `next_attempt_at` 지난 `failed` 를 `FOR UPDATE SKIP LOCKED` 로 → `in_progress`, 새 `lease_token`, `started_at=now()`, `attempt_count+1`.
3. **호출**: 트랜잭션 밖에서 LLM 호출.
4. **마감**: 성공 `done`, 실패 `failed`(`attempt_count >= LLM_JOB_MAX_ATTEMPTS` 면 `dead`). 모든 UPDATE 는 `WHERE lease_token = :tok`. 영향 행 0 이면 이미 회수된 것 → 결과 버림.
5. 마감한 게 있으면 커밋 후 앱 깨우기.

### 반영 (app-server, `apply_once`)

1. `status IN (done, dead) AND sinked_at IS NULL` 을 `FOR UPDATE SKIP LOCKED` 로 잡는다.
2. 앱 테이블에 반영(멱등 — upsert 등). `dead` 는 "처리 불가" 로 반영.
3. 성공 시 2와 **같은 트랜잭션**에서 `sinked_at = now()` 후 커밋. 실패 시 롤백하고 별도 트랜잭션으로 `apply_attempts += 1`.

## 4. 설정

| 서버 | 키                                                                                | 기본                                             |
| ---- | --------------------------------------------------------------------------------- | ------------------------------------------------ |
| 공통 | `INTERNAL_API_KEY`                                                                | **필수**(기본값 없음). 두 서버 `.env` 에 같은 값 |
| 공통 | `LLM_POLL_INTERVAL_SECONDS`                                                       | 3.0                                              |
| 공통 | `WAKE_TIMEOUT_SECONDS`                                                            | 3.0                                              |
| app  | `LLM_CONSUMER_ENABLED` / `_MIN_INTERVAL_SECONDS` / `_TIMEOUT_SECONDS`             | true / 0.5 / 30                                  |
| llm  | `LLM_POLLER_ENABLED` / `LLM_SUPERVISOR_MIN_INTERVAL_SECONDS` / `_TIMEOUT_SECONDS` | true / 0.5 / 120                                 |
| llm  | `LLM_JOB_TIMEOUT_MINUTES` / `LLM_JOB_MAX_ATTEMPTS`                                | 10 / 4                                           |

## 5. 작업 종류 (예정)

| kind        | payload                    | result                     |
| ----------- | -------------------------- | -------------------------- |
| `summarize` | `{ news_id, title, body }` | `{ summary }`              |
| `classify`  | `{ news_id, title, body }` | `{ category, confidence }` |

작업 종류를 추가하거나 payload/result 를 바꾸면 이 표를 고치고 ADR 을 남긴다.

## 6. 미구현 (TODO)

- `dispatch_once`, `apply_once`, `supervise_once` 본문
- `llm_jobs` ORM 모델 · Alembic 마이그레이션
- 재시도 백오프 정책(`next_attempt_at` 계산)
