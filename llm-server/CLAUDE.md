# llm-server

LLM 작업 처리 서버. 뉴스 요약 · 카테고리 분류 같은 LLM 호출을 맡고, **`llm_jobs` 테이블의 주인**이다. DB(`money_news`)는 app-server 와 함께 쓴다.
아키텍처: [../docs/architecture/llm-server.md](../docs/architecture/llm-server.md) · 프로토콜: [../docs/async_llm_jobs.md](../docs/async_llm_jobs.md)

## 명령어 (이 디렉터리에서)

```bash
uv run ruff format . && uv run ruff check .
uv run pytest
uv run uvicorn app.main:app --reload --port 8001
```

## 구조 규칙

- `app/core/` — 설정 · DB · 보안 · signal/consumer · waker (+ 앞으로 LLM 공급자 클라이언트 `core/llm_client.py`). 모듈을 import 하지 않는다.
- `app/modules/jobs/` — 작업 감독(supervisor): claim → LLM 호출 → 마감. 작업 종류별 처리기는 `app/modules/<task>/` (예: `summarize`, `classify`)에 두고 supervisor 가 디스패치한다.
- 프롬프트는 코드 안 문자열로 흩지 말고 `modules/<task>/prompts.py` 에 모은다.
- 이 서버는 `llm_jobs` 외의 테이블(앱 테이블)에 접근하지 않는다. 같은 DB 라도 읽지도 쓰지도 않는다. 결과는 `llm_jobs` 에 쓰고 앱을 깨울 뿐이다.

## llm_jobs 상태 전이 (불변식)

- `llm_jobs.status` 를 바꾸는 주체는 이 서버뿐이다.
- claim: `pending` 또는 재시도 대기 끝난 `failed` 를 `FOR UPDATE SKIP LOCKED` 로 잡고 새 `lease_token`, `started_at=now()`, `attempt_count+1`, `in_progress`.
- 마감 UPDATE 는 전부 `WHERE lease_token = :tok` — 토큰이 바뀌었으면(타임아웃 회수됨) 결과를 버린다.
- 실패는 `failed`, `attempt_count >= LLM_JOB_MAX_ATTEMPTS` 면 `dead`.
- `done`/`dead` 커밋 **뒤에** 앱을 깨운다. 깨우기 실패는 무시한다.
- LLM 호출은 트랜잭션 밖에서 한다(긴 호출 동안 행 잠금 금지).

## 코드 스타일

- Python 3.12, ruff(line 100, `E F I UP B`). 타입 힌트 필수.
- LLM 키(`LLM_API_KEY`)는 설정으로만 받고 로그에 찍지 않는다. 프롬프트/응답 전문도 로그 레벨 DEBUG 이하.
- LLM 호출은 테스트에서 가짜 클라이언트로 바꿀 수 있게 주입받는다.
