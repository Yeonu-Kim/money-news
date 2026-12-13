# 0005. 비밀값 기본값 제거

- 종류: 수정

---

## 2026-12-13 — 비밀번호 · 키 기본값을 코드 · compose · 예시 · 테스트에서 제거

GitGuardian 이 커밋 bf81303(docker compose 로 전체 스택 구성)의 `docker-compose.yml` 에서 "Generic Password" 2건을 잡았다(incident 43145107). 원인은 `${POSTGRES_PASSWORD:-money}` 기본값이 db 서비스와 두 서버의 `DATABASE_URL` 에 들어 있던 것이다. 사용자 지시("시크릿값들은 기본값 넣지 마")에 따라 같은 유형을 모두 찾아 없앴다.

함께 막은 구멍: 필수 필드라도 빈 문자열은 통과했다. `INTERNAL_API_KEY=""` 이면 `require_internal_key` 의 헤더 기본값 `""` 과 `compare_digest` 로 같아져 헤더 없는 요청이 인증을 통과한다. `.env.example` 을 비워 두면 실제로 생길 수 있어 비밀 필드에 `Field(min_length=1)` 를 걸었다.

규칙: 비밀값(비밀번호 · DB URL · API 키 · 내부 키)은 어디에도 기본값을 두지 않는다.

- 코드는 `Field(min_length=1)` 필수로 둔다.
- compose 는 `${VAR:?msg}` 로 쓴다.
- `.env.example` 은 값을 비워 둔다.
- 테스트 픽스처에 비밀번호가 든 URL 을 쓰지 않는다.
- 비밀이 아닌 값(`POSTGRES_USER`, `POSTGRES_DB`, 포트 등)은 기본값을 허용한다.

- `docker-compose.yml` — 수정: `POSTGRES_PASSWORD` 3곳을 `${POSTGRES_PASSWORD:?.env 에 POSTGRES_PASSWORD 가 없습니다}` 로 변경
- `.env.example`, `app-server/.env.example`, `llm-server/.env.example` — 수정: 비밀값(`POSTGRES_PASSWORD`, `money:money@` DB URL, `INTERNAL_API_KEY`)을 빈 값으로. DB URL 은 형식만 주석으로 안내. `LLM_API_KEY` 는 필수 절로 이동
- `app-server/app/core/config.py` — 수정: `DATABASE_URL`, `INTERNAL_API_KEY` 에 `Field(min_length=1)`
- `llm-server/app/core/config.py` — 수정: `DATABASE_URL`, `INTERNAL_API_KEY`, `LLM_API_KEY` 에 `Field(min_length=1)`. `LLM_API_KEY` 기본값 `""` 제거, 필수로 변경
- `app-server/tests/conftest.py`, `app-server/tests/core/test_config.py`, `llm-server/tests/conftest.py`, `llm-server/tests/core/test_config.py` — 수정: 비밀번호 없는 URL 사용, `LLM_API_KEY` 추가, 빈 문자열 거부 테스트 추가
- `CLAUDE.md`(금지 절), `db/CLAUDE.md`, `README.md` — 수정: "로컬 기본값(money/money)만 허용", "change-me 외의" 문구 제거. README 실행 절에 비밀값 채우기 단계 추가
- 검증: 두 서버에서 `uv run --locked ruff format --check` / `ruff check` / `pytest` (CI 와 동일) — app-server 8 passed, llm-server 10 passed
- 검증: compose YAML 파싱 — OK
- 검증: 추적 파일 grep — 비밀번호 기본값과 `user:pass@` 패턴 없음. `POSTGRES_USER` 기본값(money)만 남음(비밀 아님)
- 검증: `docker compose` 실행 — 미실행: WSL 에 docker CLI 없음
- 남은 일: bf81303 은 `origin/feat/project-setting` 에 이미 push 됐고 히스토리에 기본값이 남아 있다. 값은 개발용 더미("money")다. GitGuardian incident 를 무시/해결 처리할지, 히스토리를 다시 쓸지(rebase + force push)는 사용자가 정한다.
- 남은 일: 로컬 `.env` 를 채워야 한다. 루트 `.env` 의 `POSTGRES_PASSWORD`, `llm-server/.env` 의 `LLM_API_KEY`. 없으면 compose 와 llm-server 가 기동에 실패한다.
