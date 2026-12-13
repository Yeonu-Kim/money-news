# app-server

앱 API 서버. 뉴스 · 사용자 행동 로그 · 카테고리 추천을 다루고, **앱 테이블의 주인**이다. DB(`money_news`)는 llm-server 와 함께 쓴다.
아키텍처: [../docs/architecture/app-server.md](../docs/architecture/app-server.md)

## 명령어 (이 디렉터리에서)

```bash
uv run ruff format . && uv run ruff check .
uv run pytest
uv run uvicorn app.main:app --reload --port 8000
uv run alembic revision --autogenerate --rev-id <NNNN> -m "<설명>"   # 리비전 생성 (ID 는 4자리 연번)
uv run alembic upgrade head                          # 실행은 사용자가 요청할 때만
```

## 마이그레이션 (DB 전체의 유일한 주인)

- DB(`money_news`) 스키마는 이 서버의 Alembic(`alembic/`) 하나가 전부 소유한다. `llm_jobs` 도 포함한다. llm-server · news-crawler 는 스키마를 만들거나 바꾸지 않는다.
- ORM 모델은 `app.core.database.Base` 를 상속하고, 새 모델 모듈은 `alembic/env.py` 에 import 해 metadata 에 올린다.
- 제약 · 인덱스 이름은 `Base.metadata` 의 naming convention 을 따른다. autogenerate 결과는 반드시 읽고 고친다.
- `news` 를 바꾸면 news-crawler 의 Table 미러(`news-crawler/app/modules/crawl/repository.py`)도 함께 맞춘다.

## 구조 규칙

- `app/core/` — 설정 · DB 엔진 · 보안 · signal/consumer · waker. 어떤 모듈도 import 하지 않는다.
- `app/modules/<context>/` — 바운디드 컨텍스트 단위. 파일: `router.py` · `service.py` · `repository.py` · `models.py` · `schemas.py` (필요한 것만).
  - 의존 방향: `modules/* → core`. `modules/a ↛ modules/b` (필요하면 core 로 올리거나 ADR로 결정).
  - 라우터는 얇게: 입력 검증 → service 호출 → 응답 변환. 비즈니스 로직 · SQL 은 라우터에 쓰지 않는다.
  - 트랜잭션 경계는 service 다. repository 는 commit 하지 않는다.
- 새 라우터는 `app/main.py` 에 `include_router` 로 등록한다.
- 백그라운드 작업은 signal/consumer/trigger 패턴(`app/core/signals.py`)을 따른다. 새 루프를 직접 `create_task` 로 만들지 말고 `SignalConsumer` + `SignalTicker` 를 쓰고 lifespan 에 묶는다.

## `llm_jobs` 를 다룰 때

- 같은 `AsyncSessionLocal` 로 접근한다. 허용: `llm_jobs` INSERT, `sinked_at` · `apply_attempts` UPDATE. 그 외 컬럼은 llm-server 소유.
- apply 는 `FOR UPDATE SKIP LOCKED` 로 잡고, 앱 테이블 반영과 `sinked_at` 기록을 **한 트랜잭션**으로 묶는다. 반영 자체도 멱등하게 둔다(같은 job 이 두 번 반영돼도 결과가 같게).
- 등록은 원본 행 저장과 `llm_jobs` INSERT 를 한 트랜잭션으로 묶을 수 있다.
- INSERT 커밋 **뒤에** 깨운다(`waker.wake()`). 깨우기 실패는 무시한다.

## 코드 스타일

- Python 3.12, ruff(line 100, `E F I UP B`). 타입 힌트 필수, `async` 우선.
- 설정은 `get_settings()` 로만 읽는다. 환경변수를 직접 `os.environ` 으로 읽지 않는다.
- 내부 엔드포인트는 `/internal/...` 아래, `Depends(require_internal_key)` 필수.
