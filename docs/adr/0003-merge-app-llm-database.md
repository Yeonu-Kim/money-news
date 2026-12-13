# 0003. app-server · llm-server DB 통합

- 종류: 수정

---

## 2026-12-13 — DB 를 `money_news` 하나로 통합

사용자 결정: "LLM 쪽은 database 가 따로 필요 없다. app-server 와 llm-server 가 보는 database 가 동일하니 그냥 쓰면 된다."
이전에는 `money_news`(앱)와 `money_news_llm`(`llm_jobs`) 두 DB 였고, 이를 `money_news` 하나로 합쳤다.
이전 분리 근거는 "부하 · 잠금 · 백업 분리, llm-server 이전 용이성"이었으며 이번에 포기했다.

- 유지한 것: 소유권 규칙을 DB 단위에서 **테이블 · 컬럼 단위**로 옮겨 그대로 지킨다.
  - 앱 테이블은 app-server 소유이고 llm-server 는 접근하지 않는다.
  - `llm_jobs` 는 llm-server 소유이고, app-server 는 INSERT 와 `sinked_at` · `apply_attempts` UPDATE 만 한다.
- 얻는 것:
  - 운영할 DB 와 연결 설정이 하나로 준다.
  - apply 때 앱 테이블 반영과 `sinked_at` 기록을 한 트랜잭션으로 묶을 수 있다. 이전에는 분산 트랜잭션이 없어 멱등성에만 의존했다.
  - 등록 때도 원본 저장과 `llm_jobs` INSERT 를 한 트랜잭션으로 묶을 수 있다.
- 대가:
  - 소유권을 DB 경계가 아니라 규칙으로 지켜야 한다. 운영에서는 롤 권한으로 강제할 것을 권장한다.
  - `llm_jobs` 의 잦은 쓰기 · 잠금이 같은 DB 에서 일어난다.

변경 파일:

- `app-server/app/core/config.py` — 수정: `LLM_DATABASE_URL` 제거
- `app-server/app/core/database.py` — 수정: `llm_engine` · `LlmSessionLocal` 제거, 엔진 하나
- `app-server/app/main.py` — 수정: llm_engine dispose 와 `/health/db` 의 두 번째 연결 확인 제거
- `app-server/app/modules/llm_jobs/consumers.py` — 수정: 주석 갱신
- `llm-server/app/core/config.py` — 수정: 주석 갱신
- `app-server/.env.example`, `llm-server/.env.example` — 수정: `DATABASE_URL` 을 둘 다 `money_news` 로 변경, `LLM_DATABASE_URL` 제거 (로컬 `.env` 도 같이 변경, gitignore 대상)
- `app-server/tests/conftest.py`, `app-server/tests/core/test_config.py` — 수정: `LLM_DATABASE_URL` 제거
- `docker-compose.yml` — 수정: `LLM_POSTGRES_DB` 와 app-server 의 `LLM_DATABASE_URL` 제거, llm-server 의 `DATABASE_URL` 을 `POSTGRES_DB` 기반으로 변경
- `.env.example` (루트) — 수정: `LLM_POSTGRES_DB` 제거
- `db/initdb/01_create_databases.sh` — 삭제: 두 번째 DB 를 만들던 스크립트
- `db/initdb/.gitkeep` — 추가: compose 가 `db/initdb/` 를 마운트하므로 빈 디렉터리 유지
- 문서 — 수정: `CLAUDE.md`(디렉터리 지도, 섹터 경계의 DB 소유권), `app-server/CLAUDE.md`, `llm-server/CLAUDE.md`, `db/CLAUDE.md`, `README.md`, `docs/architecture/{overview,db,app-server,llm-server}.md`, `docs/async_llm_jobs.md`(시퀀스 다이어그램, 반영 단계를 한 트랜잭션으로)
- 검증: 두 서버 `ruff format --check`, `ruff check` — 통과
- 검증: `uv run pytest` — app-server 6 passed (`LLM_DATABASE_URL` 케이스가 빠져 7→6), llm-server 6 passed
- 검증: 18000/18001 포트 로컬 기동 — health 200, 로그 에러 없음
- 검증: compose YAML 파싱 — 두 서버 `DATABASE_URL` 이 모두 `${POSTGRES_DB:-money_news}` 를 가리키고 db 서비스 env 에 `LLM_POSTGRES_DB` 없음 확인
- 검증: 미실행(`docker compose` 실행): WSL 에 docker CLI 가 없음
- 참고: 남은 참조 grep 결과 `LLM_DATABASE_URL` 은 `docs/adr/0002` 의 과거 기록에만 있다(기록 불변이라 의도적으로 유지).
- 남은 일: 마이그레이션 소유가 미정이다. 같은 DB 에 Alembic 을 하나 둘지(app-server 가 `llm_jobs` 포함 전체 소유), 서버별로 둘지(`version_table` 분리) 첫 마이그레이션 전에 정해야 한다.
- 남은 일: 이미 떠 있는 compose 볼륨에는 `money_news_llm` DB 가 남아 있을 수 있다. 필요하면 사용자가 직접 정리한다.

## 2026-12-13 — 마이그레이션 소유 결정: app-server 의 Alembic 하나

앞선 기록의 "남은 일(마이그레이션 소유 미정)"을 사용자가 선택해 정했다.

- 결정: app-server 의 Alembic 하나가 `money_news` 의 **모든** 스키마(`llm_jobs` 포함)를 소유한다. 버전 테이블은 기본 `alembic_version`. llm-server 와 news-crawler 는 ORM/Table 정의만 두고 테이블을 만들거나 바꾸지 않는다.
- 기각한 대안: 서버별 Alembic + 별도 `version_table`.
- 이유: 마이그레이션 진입점이 하나가 된다. 대가는 `llm_jobs` 스키마를 바꿀 때도 app-server 리비전이 필요하다는 점이다.
- `docs/architecture/db.md` §1, `app-server/CLAUDE.md` "마이그레이션", 루트 `CLAUDE.md` 경계 규칙에 반영됨(0006 작업에서 함께 갱신).
- 남은 일: `llm_jobs` 테이블은 아직 만들지 않았다. 해당 리비전은 LLM 연동 때 추가한다.
