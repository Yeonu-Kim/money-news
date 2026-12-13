# db 아키텍처

> 상태: **초안** — 확정되는 결정은 ADR로 고정한다.
> 작성일: 2026-12-13 · 상위 문서: [overview.md](overview.md)

## 1. DB 하나, 테이블별 주인

DB 는 `money_news` 하나이고 app-server 와 llm-server 가 함께 쓴다. 소유권은 테이블 · 컬럼 단위로 나눈다.

| 테이블 | 주인 | 내용 |
| --- | --- | --- |
| 앱 테이블 | app-server | 사용자, 뉴스, 행동 로그, 추천 |
| `llm_jobs` | llm-server | 작업 큐 (`sinked_at` · `apply_attempts` 는 app-server) |

마이그레이션 소유(Alembic 하나 / 서버별 둘 + `version_table` 분리)는 **미정** — 첫 마이그레이션 전에 ADR 로 정한다.

**한 DB 로 둔 이유** (ADR 0003)
- 운영할 DB · 연결 설정이 하나로 줄어든다.
- 앱 테이블 반영과 `sinked_at` 기록을 **한 트랜잭션**으로 묶을 수 있다. 등록도 원본 행 저장과 `llm_jobs` INSERT 를 한 트랜잭션으로 묶을 수 있다.

**대가**: 소유권을 DB 경계가 아니라 규칙(그리고 운영에서는 롤 권한)으로 지켜야 한다. `llm_jobs` 의 잦은 쓰기 · 잠금이 앱 테이블과 같은 DB 에서 일어난다.

## 2. 교차 접근 규칙

- app-server → `llm_jobs`: INSERT, `sinked_at` · `apply_attempts` UPDATE 만.
- llm-server → 앱 테이블: 접근 없음(같은 DB 라도 읽지 않는다).
- (권장) 운영에서는 DB 롤을 나눠 위 규칙을 권한으로 강제한다(llm-server 롤은 `llm_jobs` 에만 GRANT, app-server 롤은 `llm_jobs` 에 INSERT + 컬럼 단위 UPDATE).

## 3. `llm_jobs` 스키마 초안

| 컬럼 | 타입 | 쓰는 쪽 | 설명 |
| --- | --- | --- | --- |
| `id` | bigserial PK | 앱(INSERT) | |
| `kind` | text | 앱 | 작업 종류 (`summarize`, `classify`, ...) |
| `ref_id` | text | 앱 | 앱 테이블의 원본 식별자 (예: news id) |
| `payload` | jsonb | 앱 | 작업 입력 |
| `status` | text | LLM | `pending` · `in_progress` · `done` · `failed` · `dead` |
| `result` | jsonb null | LLM | 성공 결과 |
| `error` | text null | LLM | 마지막 실패 사유 |
| `attempt_count` | int default 0 | LLM | |
| `lease_token` | uuid null | LLM | claim 시 발급, 마감/회수 시 비움 |
| `started_at` | timestamptz null | LLM | |
| `next_attempt_at` | timestamptz null | LLM | 재시도 대기 |
| `finished_at` | timestamptz null | LLM | done/dead 시각 |
| `sinked_at` | timestamptz null | 앱 | 앱 테이블 반영 완료 시각 |
| `apply_attempts` | int default 0 | 앱 | 반영 실패 횟수 |
| `created_at` | timestamptz default now() | 앱 | |

인덱스(예정): `(status, next_attempt_at)` claim 용, `(status) WHERE sinked_at IS NULL` apply 용, `UNIQUE (kind, ref_id)` 중복 등록 방지(재요청 정책에 따라 조정).

## 4. 상태 머신

```mermaid
stateDiagram-v2
  [*] --> pending: 앱 INSERT
  pending --> in_progress: claim
  failed --> in_progress: claim (next_attempt_at 지남)
  in_progress --> done: 성공
  in_progress --> failed: 실패 / timeout
  in_progress --> dead: 실패 & 상한 도달
  failed --> dead: timeout & 상한 도달
  done --> [*]: 앱 반영(sinked_at)
  dead --> [*]: 앱 반영(sinked_at)
```

## 5. `initdb/`

컨테이너 첫 기동(빈 볼륨) 때만 실행. DB · 롤 · 확장 생성까지만 하고 테이블은 Alembic 에 맡긴다.
DB(`money_news`)는 이미지가 `POSTGRES_DB` 로 만들기 때문에 현재 스크립트는 없다(`.gitkeep` 만).
