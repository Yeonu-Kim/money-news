# llm-server 아키텍처

> 상태: **초안** — 확정되는 결정은 ADR로 고정한다.
> 작성일: 2026-12-13 · 상위 문서: [overview.md](overview.md) · 프로토콜: [../async_llm_jobs.md](../async_llm_jobs.md)

## 1. 역할

**작업 큐 처리기.** 사용자 요청을 받지 않는다. `llm_jobs` 를 claim 해서 LLM 을 호출하고,
재시도 · 타임아웃 · 포기(dead)까지 책임진 뒤 결과를 테이블에 남기고 앱을 깨운다.
분리한 이유: LLM 호출은 느리고(수 초~수십 초) 실패가 잦고 비용이 들며 키를 다룬다.
이것을 앱 요청 경로와 다른 프로세스로 격리해 앱 지연과 장애 전파를 막는다. DB 는 app-server 와 같은 것을 쓰되 `llm_jobs` 만 다룬다.

## 2. 디렉터리 구조

```
app/
  main.py              # lifespan 에서 supervisor 시작, /internal/wake 등록
  core/
    config.py          # Settings (LLM_JOB_TIMEOUT_MINUTES, LLM_JOB_MAX_ATTEMPTS, ...)
    database.py        # engine/AsyncSessionLocal (공용 DB, llm_jobs 만 다룸)
    security.py        # require_internal_key
    signals.py, wake.py
    llm_client.py      # (예정) LLM 공급자 어댑터. 프로토콜로 정의해 테스트에서 교체
  modules/
    jobs/              # supervisor(claim·timeout·마감) + /internal/wake
      supervisor.py
      router.py
      models.py        # (예정) LlmJob ORM
      repository.py    # (예정) claim / finish / reap SQL
    summarize/         # (예정) 작업 종류별 처리기
      handler.py       # async def handle(payload, client) -> result
      prompts.py
    classify/          # (예정)
```

## 3. supervisor 한 바퀴 (`supervise_once`)

```
1. timeout 회수  : in_progress 이고 started_at + LLM_JOB_TIMEOUT_MINUTES 지난 행
                   → failed (상한이면 dead), lease_token = NULL
2. claim         : pending 또는 재시도 대기 끝난 failed 를 FOR UPDATE SKIP LOCKED
                   → in_progress, lease_token=새 UUID, started_at=now(), attempt_count+1  [커밋]
3. 처리          : job.kind 로 handler 선택 → LLM 호출 (트랜잭션 밖)
4. 마감          : 성공 done / 실패 failed|dead, WHERE id=:id AND lease_token=:tok  [커밋]
5. 깨우기        : 마감한 게 있으면 app-server 깨우기 (실패 무시)
```

- **lease_token** 이 동시성의 핵심. 타임아웃으로 회수된 작업의 늦은 결과는 토큰 불일치로 버려진다.
- 동시 처리량은 (예정) claim 배치 크기 + `asyncio.gather` 로 조절. 공급자 rate limit 은 core/llm_client 에서 세마포어로.

## 4. 작업 종류 확장 규칙

- 새 작업 종류 = `modules/<kind>/` + `handler.py` + `prompts.py`, supervisor 의 디스패치 테이블에 등록.
- handler 는 순수하게: `payload` 입력 → `result` 출력(JSON 직렬화 가능). DB 를 직접 만지지 않는다.
- payload/result 스키마는 pydantic 으로 정의하고 app-server 와 계약으로 문서화(`async_llm_jobs.md` §작업 종류).
- 같은 job 이 두 번 실행돼도 문제없어야 한다(멱등). LLM 결과 차이는 허용하되 부작용은 없어야 한다.

## 5. 실패 처리

| 상황                                    | 처리                               |
| --------------------------------------- | ---------------------------------- |
| 공급자 일시 오류(429, 5xx, 타임아웃)    | `failed`, 백오프 후 재시도         |
| 응답 파싱 실패                          | `failed` (재시도로 해결될 수 있음) |
| 입력 자체가 잘못됨                      | 즉시 `dead` (재시도 무의미)        |
| `attempt_count >= LLM_JOB_MAX_ATTEMPTS` | `dead`                             |

`dead` 도 앱에 전달된다 — 앱은 "요약 불가" 상태를 사용자에게 보여줄 수 있어야 한다.

## 6. 보안 · 관측

- `LLM_API_KEY` 는 이 서버에만. 로그에 키 · 프롬프트 전문을 남기지 않는다(DEBUG 제외).
- 설정은 `Settings`(환경변수 > `llm-server/.env`, 템플릿 `.env.example`). `DATABASE_URL`(app-server 와 같은 DB), `INTERNAL_API_KEY`(app-server 와 같은 값), `LLM_API_KEY` 는 필수로 기본값이 없고 빈 값도 거부한다.
- (예정) job 별 토큰 사용량 · 지연시간을 `llm_jobs` 컬럼 또는 별도 테이블에 기록해 비용 추적.

## 7. 테스트

- `llm_client` 를 가짜로 주입해 handler · supervisor 를 테스트.
- 상태 전이(claim/timeout/마감/토큰 불일치)는 DB 통합 테스트로.
- `SignalConsumer`/`SignalTicker` 는 `clock`/`sleep` 주입.
